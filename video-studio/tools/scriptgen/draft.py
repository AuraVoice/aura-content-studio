"""`studio.py explain draft <slug>` and `studio.py explain pod-setup` (SPEC-scriptgen).

draft: videos/<slug>/brief.json -> ledger row (briefed) -> new pod -> 3 samples -> terminate ->
videos/<slug>/samples.json + ledger row (generated, writer gemma). Exit 0.
If any pod step fails: terminate, ledger row writer claude with pod_failed, exit 3, so the agent writes the
script itself and the day's video still gets made. Any other problem (bad brief, ledger) exits 1.

pod-setup (one time, paid, asked for by the owner): fills the network volume with the base model, the
adapter, a venv and gen_one.py, then runs one smoke generation and terminates.
"""
from __future__ import annotations

import json
import shlex
import time
from pathlib import Path

from explainer.common import VIDEOS, StageError, read_json, write_json

from . import ledger, remote
from .remote import PodError

POD_DIR = Path(__file__).resolve().parent / "pod"
EXIT_POD_FAILED = 3
HOOK_TYPES = {"question", "shock", "story", "myth", "number", "contrast", "statement"}


def load_brief(vdir: Path) -> dict:
    """brief.json as the agent wrote it, checked for the fields the model and the gate need."""
    b = read_json(vdir / "brief.json")
    problems = []
    if not isinstance(b, dict):
        raise StageError("brief: brief.json must be a JSON object")
    for k in ("topic", "length_s", "hook_type", "key_points"):
        if k not in b:
            problems.append(f"missing {k}")
    pts = b.get("key_points") or []
    if not isinstance(pts, list) or not 4 <= len(pts) <= 16:
        problems.append("key_points needs 4 to 16 items")
    ids = set()
    for k, p in enumerate(pts if isinstance(pts, list) else []):
        for f in ("id", "text", "source_url", "quote"):
            if not isinstance(p, dict) or not str(p.get(f, "")).strip():
                problems.append(f"key_points[{k}] missing {f}")
        if isinstance(p, dict):
            if p.get("id") in ids:
                problems.append(f"key_points[{k}] repeats id {p.get('id')}")
            ids.add(p.get("id"))
            if len(str(p.get("text", "")).split()) > 14:
                problems.append(f"key_points[{k}] ({p.get('id')}) is over 14 words")
    for k, c in enumerate(b.get("ctas") or []):
        if not isinstance(c, dict) or not c.get("id") or not c.get("text"):
            problems.append(f"ctas[{k}] needs id and text")
    if b.get("hook_type") not in HOOK_TYPES:
        problems.append(f"hook_type must be one of {', '.join(sorted(HOOK_TYPES))}")
    if not isinstance(b.get("length_s"), (int, float)) or not 20 <= b["length_s"] <= 90:
        problems.append("length_s must be 20 to 90")
    if problems:
        raise StageError("brief: " + "; ".join(problems))
    return b


def model_messages(brief: dict) -> list[dict]:
    """The chat shape the adapter was trained on, as in the 2026-12-12 ledger rows."""
    system = f"category: {brief.get('category', 'explainer')} | performance: high | length: {int(brief['length_s'])}s"
    user = {"topic": brief["topic"], "key_points": [p["text"] for p in brief["key_points"]],
            "hook_type": brief["hook_type"]}
    return [{"role": "system", "content": system}, {"role": "user", "content": json.dumps(user, ensure_ascii=False)}]


def remote_paths(cfg: dict) -> dict:
    m = cfg["volume_mount"]
    return {"py": f"{m}/venv/bin/python", "gen": f"{m}/scriptgen/gen_one.py",
            "adapter": f"{m}/scriptgen/adapters/{cfg['adapter']}/{cfg['checkpoint']}", "hf": f"{m}/hf"}


SAMPLE_KEYS = {"n": int, "seed": int, "text": str, "new_tokens": int, "ended": bool}


def parse_samples(out: str, want: int) -> list[dict]:
    """gen_one.py's stdout lines, each checked for every key and type the ledger and the gate read."""
    samples = []
    for line in out.splitlines():
        if not line.strip().startswith("{"):
            continue
        try:
            s = json.loads(line)
        except json.JSONDecodeError as e:
            raise PodError("generate", f"bad JSON line from the pod ({e}): {line[:200]}") from e
        bad = [k for k, t in SAMPLE_KEYS.items() if not isinstance(s.get(k), t)]
        if bad:
            raise PodError("generate", f"sample without {', '.join(bad)}: {line[:200]}")
        samples.append(s)
    if len(samples) != want:
        raise PodError("generate", f"expected {want} samples, got {len(samples)}: {out[-300:]}")
    return samples


def generate_on_pod(slug: str, name: str, request: dict, stop_after_min: float) -> tuple[list[dict], dict]:
    """New pod, one generation, terminate in finally. Returns (samples, pod facts for the ledger).
    Every failure here is a PodError with its cause, so the caller can fall back to writer claude."""
    cfg = remote.config()
    rp_paths = remote_paths(cfg)
    prov = remote.provider()
    remote.require_no_stale()
    pod = prov.create_pod(name, stop_after_min)
    t0 = time.time()
    finished = False
    try:
        host, port = prov.wait_ssh(pod["id"])
        ready_s = round(time.time() - t0, 1)
        cmd = (f"HF_HOME={rp_paths['hf']} HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "
               f"{rp_paths['py']} {rp_paths['gen']}")
        t1 = time.time()
        try:
            out = remote.ssh_run(host, port, cmd, "generate", cfg["timeouts_s"]["generate"], stdin=json.dumps(request))
        except OSError as e:  # ssh missing or not runnable on this PC
            raise PodError("generate", f"could not run ssh: {type(e).__name__}: {e}") from e
        gen_s = round(time.time() - t1, 1)
        samples = parse_samples(out, request["samples"])
        finished = True
    finally:
        confirmed = prov.terminate(pod["id"], "draft finished" if finished else "draft failed")
        ledger.upsert(slug, pod_terminate="confirmed" if confirmed else f"unconfirmed {pod['id']}")
        if not confirmed:
            print(f"scriptgen: terminate unconfirmed for pod {pod['id']}; check the {prov.NAME} console")
    secs, cost = remote.seconds_and_cost(pod)
    facts = {"provider": prov.NAME, "pod": pod["id"], "gpu": pod["gpu"], "ssh_ready_s": ready_s, "generate_s": gen_s,
             "pod_seconds": secs, "cost_usd": cost, "terminate_confirmed": confirmed}
    return samples, facts


def cmd_draft(slug: str) -> int:
    vdir = VIDEOS / slug
    try:
        brief = load_brief(vdir)
    except StageError as e:
        print(f"explain: draft: {e}")
        return 1
    existing = ledger.get(slug)
    if existing and (existing.get("writer") or existing.get("samples")):
        print(f"explain: draft: {slug} already has a ledger row with drafts or a writer ({existing.get('status')}); "
              "a row is never overwritten")
        return 1
    cfg = remote.config()
    messages = model_messages(brief)
    ledger.upsert(slug, genre=brief.get("category", "explainer"), topic=brief["topic"], brief=messages,
                  sources=sorted({p["source_url"] for p in brief["key_points"]}), status="briefed",
                  writer=None, pod_failed=None, pod_terminate=None)
    request = {"messages": messages, "base": cfg["base"], "adapter_path": remote_paths(cfg)["adapter"],
               "samples": cfg["samples"], "seed": cfg["seed"], "sampling": cfg["sampling"]}
    t0 = time.time()
    try:
        samples, facts = generate_on_pod(slug, f"scriptgen-{slug}"[:60], request, cfg["stop_after_min"])
    except PodError as e:
        remote.event("pod_failed", slug=slug, step=e.step, reason=str(e)[:600])
        ledger.upsert(slug, writer="claude", pod_failed=str(e)[:600])
        print(f"explain: draft: pod failed, the agent writes the script ({e})")
        return EXIT_POD_FAILED
    write_json(vdir / "samples.json", samples)
    model = {"base": cfg["base"], "adapter": cfg["adapter"], "checkpoint": cfg["checkpoint"],
             "sampling": cfg["sampling"], "seed": f"torch.manual_seed({cfg['seed']}), one batch, tools/scriptgen/pod/gen_one.py",
             "pod": f"{facts['provider']} {facts['gpu']}, {facts['pod']}, {facts['generate_s']} s for {len(samples)} samples, "
                    f"{facts['pod_seconds']} s billed, ${facts['cost_usd']}",
             **facts}
    ledger.upsert(slug, model=model, samples=samples, status="generated", writer="gemma")
    remote.event("samples", slug=slug, samples=len(samples), truncated=sum(not s["ended"] for s in samples),
                 seconds=round(time.time() - t0, 1))
    print(f"explain: draft: {len(samples)} samples ({sum(not s['ended'] for s in samples)} truncated) in "
          f"{time.time() - t0:.0f} s; videos/{slug}/samples.json")
    return 0


def cmd_pod_setup() -> int:
    """One time: base model, adapter, venv and gen_one.py onto the network volume, then a smoke generation."""
    cfg = remote.config()
    rp_paths = remote_paths(cfg)
    hf_token_file = Path.home() / ".cache" / "huggingface" / "token"
    if not hf_token_file.exists():
        print(f"explain: pod-setup: {hf_token_file} not found; run `huggingface-cli login` (Gemma is gated)")
        return 1
    adapter = Path(cfg["adapter_local"])
    if not (adapter / "adapter_model.safetensors").exists():
        print(f"explain: pod-setup: no adapter_model.safetensors in {adapter}")
        return 1
    smoke = next((r for r in reversed(ledger.rows()) if r.get("brief") and r.get("model")), None)
    if smoke is None:
        print("explain: pod-setup: no ledger row with a brief to smoke-test with")
        return 1
    try:
        prov = remote.provider()
        remote.require_no_stale()
        pod = prov.create_pod("scriptgen-setup", cfg["setup_stop_after_min"])  # token goes over SSH stdin, not pod env
    except PodError as e:  # nothing was created, or create_pod saved the id in pod.json for the next start
        print(f"explain: pod-setup: FAILED at {e}")
        return 1
    print(f"explain: pod-setup: pod {pod['id']} on {pod['gpu']}")
    try:
        host, port = prov.wait_ssh(pod["id"])
        m = cfg["volume_mount"]
        remote.ssh_run(host, port, f"mkdir -p {shlex.quote(rp_paths['adapter'])} {m}/scriptgen", "setup", 60)
        keep = ("adapter_config.json", "adapter_model.safetensors", "tokenizer.json", "tokenizer_config.json",
                "special_tokens_map.json", "chat_template.jinja")
        for name in keep:
            if (adapter / name).exists():
                remote.scp_to(host, port, adapter / name, rp_paths["adapter"] + "/", "setup")
        remote.scp_to(host, port, POD_DIR / "gen_one.py", rp_paths["gen"], "setup")
        print("explain: pod-setup: adapter and gen_one.py uploaded; installing and downloading the base model")
        remote.ssh_run(host, port,
                       f"read -r HF_TOKEN && export HF_TOKEN && "
                       f"(test -x {rp_paths['py']} || python -m venv --system-site-packages {m}/venv); "
                       f"{rp_paths['py']} -m pip install -q 'transformers>=4.50' 'peft>=0.15' accelerate "
                       f"'huggingface_hub[cli]' && HF_HOME={rp_paths['hf']} {m}/venv/bin/huggingface-cli download "
                       f"{shlex.quote(cfg['base'])} --exclude '*.gguf' > /dev/null",
                       "setup", 2400, stdin=hf_token_file.read_text(encoding="utf-8").strip() + "\n")
        req = {"messages": smoke["brief"], "base": cfg["base"], "adapter_path": rp_paths["adapter"],
               "samples": 1, "seed": cfg["seed"], "sampling": {**cfg["sampling"], "max_new_tokens": 120}}
        out = remote.ssh_run(host, port, f"HF_HOME={rp_paths['hf']} HF_HUB_OFFLINE=1 {rp_paths['py']} {rp_paths['gen']}",
                             "setup", cfg["timeouts_s"]["generate"], stdin=json.dumps(req))
        print("explain: pod-setup: smoke sample:\n" + out.strip()[:600])
    except (PodError, OSError) as e:  # OSError: ssh or scp missing or not runnable on this PC
        print(f"explain: pod-setup: FAILED at {type(e).__name__}: {e}")
        return 1
    finally:
        ok = prov.terminate(pod["id"], "pod-setup finished")
        secs, cost = remote.seconds_and_cost(pod)
        print(f"explain: pod-setup: pod {'terminated' if ok else 'TERMINATE UNCONFIRMED, check the console'}; "
              f"{secs:.0f} s, ${cost}")
    return 0
