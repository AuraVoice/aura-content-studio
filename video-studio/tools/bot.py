"""Telegram trigger for the explainer pipeline. Runs on the owner's PC (renders need it).

  python video-studio/tools/bot.py

Long-polls the Telegram Bot API (no public URL, no webhook) and answers only EXPLAINER_CHAT_ID.
Keys in the repo's .env: EXPLAINER_BOT_TOKEN (a bot made with @BotFather, not the dormant app's bot)
and EXPLAINER_CHAT_ID.

  /explain <topic>                     new explainer; the video comes back with Approve / Reject
  /redo <slug> <what to change>        rerun an explainer with a note
  /results <slug> <youtube|instagram|tiktok> hold <pct> watch <pct> [views <n>]
  /queue                               running, queued and recent explainers

One run at a time: two renders on one PC fight over Chrome and video-studio/.build/.
Each run is a headless Claude Code session (`claude -p`) with tools limited to reading, writing,
web research and `studio.py`. Events go to video-studio/.bot/bot.jsonl (gitignored).
"""
from __future__ import annotations

import json
import os
import queue
import random
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from explainer.common import REPO, STUDIO, VIDEOS, load_env, read_json, update_video  # noqa: E402
from scriptgen import gate, ledger  # noqa: E402
from scriptgen import remote as scriptgen_pod  # noqa: E402

BOT_DIR = STUDIO / ".bot"
EVENTS = BOT_DIR / "bot.jsonl"
STATE = BOT_DIR / "state.json"
PROMPT = STUDIO / "tools" / "explainer" / "agent_prompt.md"
BRIEF_PROMPT = STUDIO / "tools" / "explainer" / "agent_brief.md"
STUDIO_PY = STUDIO / "tools" / "studio.py"

LINES_RULE = ("The spoken lines are the lines of videos/{slug}/script.md in order, word for word; you may split a "
              "long line in two, never change or add a fact.")
SCRIPT_STEP_GEMMA = (
    "1. Script. videos/{slug}/samples.json holds drafts from the fine-tuned model, written from "
    "videos/{slug}/brief.json. Run `python video-studio/tools/studio.py explain gate {slug}`. It judges every draft "
    "against the brief. Exit 0: script.md is written, go to 2 (exit 1 saying it already passed means the same, on a resumed run). Exit 4: it names one draft and the claims in it that no "
    "brief point states. Copy that draft to videos/{slug}/script.md, cut or rewrite only those claims using brief "
    "points (never add a number, name or fact), list every change as {{\"change\", \"why\"}} in "
    "videos/{slug}/edits.json, then run `python video-studio/tools/studio.py explain gate {slug} --script`. Exit 5, or "
    "exit 4 after your fix: stop and end with `RESULT: failed gate: <reason>`.")
SCRIPT_STEP_CLAUDE = (
    "1. Script. The fine-tuned model was not available ({reason}). Write videos/{slug}/script.md yourself from "
    "videos/{slug}/brief.json: 8 to 10 lines, 40 to 60 s spoken, the hook first, only facts the brief states. Run "
    "`python video-studio/tools/studio.py explain gate {slug} --script`. Exit 4: fix only the named claims, list "
    "each change as {{\"change\", \"why\"}} in videos/{slug}/edits.json, and run it once more. Exit 5: stop and end "
    "with `RESULT: failed gate: <reason>`.")
SCRIPT_STEP_PASSED = ("1. Script. videos/{slug}/script.md already passed the claims gate (a resumed run). Do not change "
                      "it and do not run explain gate; go to 2.")
SCRIPT_STEP_REDO = ("1. The script was already checked against the brief. Change episode.json only as the owner "
                    "asks; any fact you add needs its exact quote from a source page.")


# The run reads web pages, so it is treated as untrusted: it may read only video-studio/ (no secrets live
# there), write only its own files, and run only its own studio.py commands. No acceptEdits mode: anything
# not listed is denied. Per phase: "brief" writes brief.json only and runs nothing; "build" writes the
# script, edits and episode and runs the gate and explain run; "redo" writes episode.json and runs explain run.
def agent_tools(slug: str, phase: str = "build") -> tuple[str, str]:
    vdir = f"./video-studio/videos/{slug}"
    run = [f"python video-studio/tools/studio.py explain run {slug}",
           f"python video-studio/tools/studio.py explain run {slug} --from:*"]
    files, cmds = {
        "brief": ([f"{vdir}/brief.json"], []),
        "build": ([f"{vdir}/episode.json", f"{vdir}/script.md", f"{vdir}/edits.json"],
                  run + [f"python video-studio/tools/studio.py explain gate {slug}",
                         f"python video-studio/tools/studio.py explain gate {slug} --script"]),
        "redo": ([f"{vdir}/episode.json"], run),
    }[phase]
    allowed = ",".join(["Read(./video-studio/**)", "Glob(./video-studio/**)", "Grep(./video-studio/**)",
                        "WebSearch", "WebFetch"]
                       + [f"{t}({f})" for f in files for t in ("Write", "Edit")]
                       + [f"{shell}({c})" for c in cmds for shell in ("Bash", "PowerShell")])
    denied = ",".join(["Read(**/.env)", "Read(**/.env.*)", "Read(~/**)", "Read(//c/Users/*/.claude/**)"])
    return allowed, denied

load_env()
TOKEN = os.environ.get("EXPLAINER_BOT_TOKEN", "")
CHAT = os.environ.get("EXPLAINER_CHAT_ID", "")
API = f"https://api.telegram.org/bot{TOKEN}/"

jobs: "queue.Queue[dict]" = queue.Queue()
state_lock = threading.Lock()


def event(kind: str, **fields) -> None:
    BOT_DIR.mkdir(exist_ok=True)
    with EVENTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "event": kind, **fields}) + "\n")


def load_state() -> dict:
    return read_json(STATE, default={"offset": 0, "pending": [], "running": None, "awaiting_reason": None})


def save_state(st: dict) -> None:
    BOT_DIR.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(st, indent=2), encoding="utf-8")


# ------------------------------------------------------------------ Telegram
def tg(method: str, payload: dict | None = None, timeout: int = 40, files: dict | None = None) -> dict:
    """One Bot API call, at most 2 retries: 429 (after retry_after), 5xx, and connection errors. A read
    timeout is retried only for getUpdates; a send* call may already have arrived, so it is not resent."""
    for attempt in range(3):
        if files:
            boundary = uuid.uuid4().hex
            body = b""
            for k, v in (payload or {}).items():
                body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode()
            for k, path in files.items():
                body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{Path(path).name}\"\r\n"
                         "Content-Type: application/octet-stream\r\n\r\n").encode() + Path(path).read_bytes() + b"\r\n"
            body += f"--{boundary}--\r\n".encode()
            req = urllib.request.Request(API + method, data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        else:
            req = urllib.request.Request(API + method, data=json.dumps(payload or {}).encode(),
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            detail = e.read()[:300].decode(errors="replace")
            if e.code == 429 and attempt < 2:
                m = re.search(r'"retry_after"\s*:\s*(\d+)', detail)
                time.sleep(int(m.group(1)) if m else 5)
                continue
            if e.code >= 500 and attempt < 2:
                time.sleep(2 ** attempt + random.random())
                continue
            raise RuntimeError(f"Telegram {method} HTTP {e.code}: {detail}")
        except urllib.error.URLError as e:  # could not connect: nothing was sent
            if attempt == 2:
                raise RuntimeError(f"Telegram {method} unreachable: {e.reason}")
            time.sleep(2 ** attempt + random.random())
        except TimeoutError as e:  # sent, no answer in time
            if method != "getUpdates" or attempt == 2:
                raise RuntimeError(f"Telegram {method} timed out after sending ({e}); not resent")
            time.sleep(2 ** attempt + random.random())
    raise RuntimeError(f"Telegram {method} kept failing")


def say(text: str, buttons: list | None = None) -> None:
    payload: dict = {"chat_id": CHAT, "text": text[:4000]}
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": [buttons]}
    tg("sendMessage", payload)


# ------------------------------------------------------------------ runs
def make_slug(topic: str) -> str:
    words = re.findall(r"[a-z0-9]+", topic.split("|")[0].lower())
    stop = {"the", "a", "an", "of", "to", "and", "is", "in", "on", "for", "why", "how", "what", "who"}
    core = [w for w in words if w not in stop][:5] or ["explainer"]
    base = f"{date.today().isoformat()}-{'-'.join(core)}"[:48].rstrip("-")
    slug, n = base, 2
    while (VIDEOS / slug).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


def studio(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(STUDIO_PY), *args], cwd=REPO, capture_output=True, text=True)


def run_job(job: dict) -> None:
    slug, topic = job["slug"], job["topic"]
    vdir = VIDEOS / slug
    if not job.get("redo") and not (vdir / "episode.json").exists():  # exists when a run resumes after a restart
        r = studio("explain", "new", slug, "--topic", topic, "--trigger", "telegram")
        if r.returncode:
            raise RuntimeError(f"explain new failed: {(r.stderr or r.stdout).strip()[-300:]}")
    redo = f"\nThis is a redo. The owner asked: {job['redo']}\nThe folder already exists; change episode.json, then rerun.\n" if job.get("redo") else ""
    log = vdir / "agent.log"
    t0 = time.time()
    # a redo must not send back the previous run's MP4: reset the status, and require a fresh file below
    update_video(vdir, status="building", failed_stage=None, failed_reason=None)
    if job.get("redo"):
        script_step, lines_rule = SCRIPT_STEP_REDO, ""
    else:
        script_step, lines_rule = prepare_script(slug, topic, log)
    prompt = PROMPT.read_text(encoding="utf-8").format(
        slug=slug, topic=topic, redo=redo, script_step=script_step.format(slug=slug, reason=pod_reason(slug)),
        lines_rule=lines_rule.format(slug=slug))
    code = run_agent(slug, prompt, "redo" if job.get("redo") else "build", log)
    meta = read_json(vdir / "video.json")
    mp4 = vdir / "renders" / "vertical-1080x1920.mp4"
    minutes = (time.time() - t0) / 60
    row = ledger.get(slug) or {}
    blocked = gate.build_blocked(slug)
    if blocked:
        meta = {**meta, "status": "failed", "failed_stage": "gate", "failed_reason": blocked}
    if meta.get("status") == "waiting_review" and mp4.exists() and mp4.stat().st_mtime > t0:
        sc = meta.get("score", {})
        writer = (f"\nwriter {row['writer']}, facts fixed {row.get('facts_fixed')}/{row.get('facts_total')}"
                  + (f" (pod failed: {row['pod_failed'][:120]})" if row.get("pod_failed") else "")) if row.get("writer") else ""
        caption = (f"{meta['title']}\n{slug}\n{sc.get('duration_s')} s, {sc.get('shots')} shots, first cut "
                   f"{sc.get('first_cut_s')} s, claims {sc.get('claims_sourced')}/{sc.get('claims_total')}, "
                   f"built in {minutes:.0f} min{writer}")
        if mp4.stat().st_size > 50 * 1024 * 1024:
            say(caption + f"\nThe MP4 is over Telegram's 50 MB limit; it is at {mp4.relative_to(REPO)}",
                [{"text": "Approve", "callback_data": f"v|yes|{slug}"}, {"text": "Reject", "callback_data": f"v|no|{slug}"}])
        else:
            tg("sendVideo", {"chat_id": CHAT, "caption": caption[:1000], "supports_streaming": "true",
                             "reply_markup": json.dumps({"inline_keyboard": [[{"text": "Approve", "callback_data": f"v|yes|{slug}"},
                                                                                {"text": "Reject", "callback_data": f"v|no|{slug}"}]]})},
               timeout=300, files={"video": str(mp4)})
        event("sent", slug=slug, minutes=round(minutes, 1))
    else:
        gate_rejected = row.get("status") == "rejected"
        reason = ((row.get("gate") or {}).get("result") if gate_rejected else None) or meta.get("failed_reason") \
            or f"claude exited {code} without a render"
        stage = "gate" if gate_rejected else (meta.get("failed_stage") or "agent")
        tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-20:])
        say(f"Failed: {slug}\nStage: {stage}\n{reason[:1500]}\n\nLast lines of agent.log:\n{tail[-1800:]}")
        event("failed", slug=slug, stage=stage, reason=reason[:300], minutes=round(minutes, 1))


def run_agent(slug: str, prompt: str, phase: str, log: Path) -> int:
    allowed, denied = agent_tools(slug, phase)
    with log.open("a", encoding="utf-8") as f:
        f.write(f"$ claude -p <{phase} prompt for {slug}>  ({datetime.now().isoformat(timespec='seconds')})\n")
        f.flush()
        code = subprocess.call(["claude", "-p", prompt, "--allowedTools", allowed, "--disallowedTools", denied],
                               cwd=REPO, stdout=f, stderr=subprocess.STDOUT)
        f.write(f"exit={code}\n")
    return code


def pod_reason(slug: str) -> str:
    return ((ledger.get(slug) or {}).get("pod_failed") or "no reason recorded")[:300]


def prepare_script(slug: str, topic: str, log: Path) -> tuple[str, str]:
    """SPEC-scriptgen steps A and draft: the brief (Claude), then drafts on RunPod. Each step is skipped when
    its output exists, so a run resumed after a restart does not pay for a second pod."""
    vdir = VIDEOS / slug
    if not (vdir / "brief.json").exists():
        code = run_agent(slug, BRIEF_PROMPT.read_text(encoding="utf-8").format(slug=slug, topic=topic), "brief", log)
        if not (vdir / "brief.json").exists():
            tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-12:])
            raise RuntimeError(f"brief: the agent wrote no brief.json (exit {code})\n{tail[-1200:]}")
    row = ledger.get(slug) or {}
    if not (vdir / "samples.json").exists() and not row.get("writer"):
        r = studio("explain", "draft", slug)
        with log.open("a", encoding="utf-8") as f:
            f.write(f"$ studio.py explain draft {slug}\n{r.stdout}{r.stderr}exit={r.returncode}\n")
        term = str((ledger.get(slug) or {}).get("pod_terminate") or "")
        if term.startswith("unconfirmed"):  # a pod may still bill: the owner hears it now, not in a log
            event("terminate_unconfirmed", slug=slug, pod=term.split()[-1])
            say(f"scriptgen: terminate unconfirmed for pod {term.split()[-1]}; check the {scriptgen_pod.config()['provider']} console")
        if r.returncode == 3:
            event("pod_failed", slug=slug, reason=pod_reason(slug))
            say(f"{slug}: the script model's pod failed, so Claude writes this one.\n{pod_reason(slug)}")
        elif r.returncode:
            raise RuntimeError(f"explain draft failed: {(r.stderr or r.stdout).strip()[-600:]}")
        else:
            event("drafted", slug=slug)
    row = ledger.get(slug) or {}
    if (row.get("gate") or {}).get("result") == "pass":
        return SCRIPT_STEP_PASSED, LINES_RULE
    return (SCRIPT_STEP_GEMMA if row.get("writer") == "gemma" else SCRIPT_STEP_CLAUDE), LINES_RULE


def worker() -> None:
    while True:
        job = jobs.get()
        with state_lock:
            st = load_state(); st["running"] = job; save_state(st)
        event("started", slug=job["slug"], redo=bool(job.get("redo")))
        try:
            run_job(job)
        except Exception as e:  # noqa: BLE001 - reported to the owner with its type, never swallowed
            event("failed", slug=job["slug"], stage="bot", reason=f"{type(e).__name__}: {e}"[:300])
            try:
                say(f"Failed: {job['slug']}\n{type(e).__name__}: {e}")
            except RuntimeError as e2:
                event("failed", slug=job["slug"], stage="telegram", reason=str(e2)[:300])
        with state_lock:
            st = load_state()
            st["running"] = None
            st["pending"] = [j for j in st["pending"] if j["slug"] != job["slug"] or j.get("redo") != job.get("redo")]
            save_state(st)


def enqueue(job: dict) -> None:
    with state_lock:
        st = load_state()
        ahead = len(st["pending"]) + (1 if st["running"] else 0)
        st["pending"].append(job); save_state(st)
    jobs.put(job)
    say(f"Started: {job['slug']}" if ahead == 0 else f"Queued: {job['slug']} ({ahead} ahead)")


# ------------------------------------------------------------------ commands
def queue_text() -> str:
    st = load_state()
    lines = [f"Running: {st['running']['slug']}" if st["running"] else "Running: nothing"]
    lines += [f"Queued: {j['slug']}" for j in st["pending"] if not st["running"] or j["slug"] != st["running"]["slug"]]
    recent = sorted((read_json(p) for p in VIDEOS.glob("*/video.json")), key=lambda m: m.get("created", ""), reverse=True)
    for m in [m for m in recent if m.get("kind") == "explainer"][:10]:
        lines.append(f"{m['status']}: {m['slug']}")
    return "\n".join(lines)


def handle_text(text: str) -> None:
    st = load_state()
    cmd, _, rest = text.strip().partition(" ")
    cmd = cmd.split("@")[0].lower()
    rest = rest.strip()
    if st.get("awaiting_reason") and not cmd.startswith("/"):
        slug = st["awaiting_reason"]
        r = studio("verdict", slug, "no", "--reason", text.strip())
        with state_lock:
            st = load_state(); st["awaiting_reason"] = None; save_state(st)
        event("rejected", slug=slug, reason=text.strip()[:300])
        say(f"Rejected: {slug}. Reason saved." if r.returncode == 0 else f"Could not save the verdict: {r.stderr.strip()[-300:]}")
        return
    if cmd == "/explain" and rest:
        event("received", command="explain")
        enqueue({"slug": make_slug(rest), "topic": rest})
    elif cmd == "/redo" and rest:
        slug, _, note = rest.partition(" ")
        if not (VIDEOS / slug / "episode.json").exists() or not note.strip():
            say("Usage: /redo <slug> <what to change>. /queue lists slugs.")
            return
        event("received", command="redo", slug=slug)
        enqueue({"slug": slug, "topic": read_json(VIDEOS / slug / "video.json").get("topic", slug), "redo": note.strip()})
    elif cmd == "/results" and rest:
        parts = rest.split()
        if len(parts) < 2 or not (VIDEOS / parts[0] / "video.json").exists():
            say("Usage: /results <slug> <youtube|instagram|tiktok> hold 64 watch 52 [views 1200]")
            return
        pairs = dict(zip(parts[2::2], parts[3::2]))
        args = ["results", parts[0], "--platform", parts[1]]
        for name, flag in (("hold", "--hold3"), ("watch", "--watch"), ("views", "--views")):
            if name in pairs:
                args += [flag, pairs[name].rstrip("%")]
        r = studio(*args)
        event("results", slug=parts[0], ok=r.returncode == 0)
        say("Saved." if r.returncode == 0 else f"Not saved: {(r.stderr or r.stdout).strip()[-300:]}")
    elif cmd == "/queue":
        say(queue_text())
    else:
        say("Commands:\n/explain <topic>\n/redo <slug> <what to change>\n"
            "/results <slug> <youtube|instagram|tiktok> hold <pct> watch <pct> [views <n>]\n/queue")


def handle_callback(cb: dict) -> None:
    tg("answerCallbackQuery", {"callback_query_id": cb["id"]})
    kind, verdict, slug = (cb.get("data", "") + "||").split("|")[:3]
    if kind != "v" or not (VIDEOS / slug / "video.json").exists():
        return
    if verdict == "yes":
        r = studio("verdict", slug, "yes")
        event("approved", slug=slug)
        say(f"Approved: {slug}. Post it, then send /results {slug} <platform> hold <pct> watch <pct> after 48 h."
            if r.returncode == 0 else f"Could not save the verdict: {r.stderr.strip()[-300:]}")
    else:
        with state_lock:
            st = load_state(); st["awaiting_reason"] = slug; save_state(st)
        say(f"Why reject {slug}? Your next message is saved as the reason.")


def main() -> None:
    if not TOKEN or not CHAT:
        sys.exit("bot: EXPLAINER_BOT_TOKEN and EXPLAINER_CHAT_ID must be set in .env")
    stale = scriptgen_pod.cleanup_stale()  # a pod left running by a crash: terminate before any new job
    if stale:
        event("stale_pod", result=stale)
        say(stale)
    threading.Thread(target=worker, daemon=True).start()
    st = load_state()
    for job in st["pending"]:  # runs that were queued or running when the bot stopped
        jobs.put(job)
    if st["pending"]:
        say(f"Bot restarted; resuming {len(st['pending'])} queued run(s).")
    print("bot: listening (Ctrl+C to stop)")
    while True:
        try:
            res = tg("getUpdates", {"offset": load_state()["offset"], "timeout": 30,
                                    "allowed_updates": ["message", "callback_query"]}, timeout=40)
        except RuntimeError as e:
            print(f"bot: {e}; retrying in 10 s")
            event("failed", stage="getUpdates", reason=str(e)[:300])
            time.sleep(10)
            continue
        for up in res.get("result", []):
            with state_lock:
                st = load_state(); st["offset"] = up["update_id"] + 1; save_state(st)
            msg, cb = up.get("message"), up.get("callback_query")
            chat = str((msg or {}).get("chat", {}).get("id") or (cb or {}).get("message", {}).get("chat", {}).get("id", ""))
            if chat != CHAT:
                event("ignored", reason="other_chat")
                continue
            try:
                if cb:
                    handle_callback(cb)
                elif msg and msg.get("text"):
                    handle_text(msg["text"])
            except Exception as e:  # noqa: BLE001 - one bad update must not stop the poll loop; logged with its type
                event("failed", stage="reply", reason=f"{type(e).__name__}: {e}"[:300])
                print(f"bot: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
