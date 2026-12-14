"""RunPod pods for script drafts: create, wait for SSH, run over SSH, terminate (SPEC-scriptgen).

The API calls are lifted from PraxisMOE `runpod/budget.py` (rp, get_pod, pod_is_gone, terminate) and
`.context/4-scratchpad/train_pod.py` (create, ssh), which ran live in December 2026. Differences: the
terminate loop is bounded (3 tries) so a down API cannot freeze the Telegram bot, and the live pod id is
kept in video-studio/.scriptgen/pod.json until RunPod confirms it gone, so a crash between create and
terminate is cleaned up on the next start. Every pod also carries stopAt, so RunPod stops it on its own.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from explainer.common import STUDIO, load_env

API = "https://api.runpod.io/v2"
CONFIG = STUDIO / "scriptgen.json"
STATE_DIR = STUDIO / ".scriptgen"
POD_FILE = STATE_DIR / "pod.json"
EVENTS = STATE_DIR / "events.jsonl"
TERMINATE_TRIES = 3
CONNECT_S = 25          # ssh ConnectTimeout is 20 s: a 255 after this was a drop, not a connect failure
CONFIRM_S = 60          # per try: at most about 15 + 15 + 60 s, so 3 tries stay under 5 min


class PodError(Exception):
    """A pod step failed. `step` is create, ssh, generate, setup or config; the message keeps the cause."""

    def __init__(self, step: str, msg: str):
        super().__init__(f"{step}: {msg}")
        self.step = step


def config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def event(kind: str, **fields) -> None:
    STATE_DIR.mkdir(exist_ok=True)
    with EVENTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "event": kind, **fields}) + "\n")


def runpod_key() -> str:
    load_env()
    key = os.environ.get("RUNPOD_API_KEY")
    if not key:
        raise PodError("config", "RUNPOD_API_KEY is not set (.env at the repo root or the environment)")
    return key


def rp(method: str, path: str, body: dict | None = None, timeout: float = 30) -> tuple[int, object]:
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Authorization", f"Bearer {runpod_key()}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:500]
    except Exception as e:  # noqa: BLE001 - transport, TLS, torn read, non-JSON body: status 0 carries the cause
        return 0, f"{type(e).__name__}: {str(e)[:300]}"


def get_pod(pod: str, timeout: float = 30) -> tuple[str, dict | None, str]:
    """('ok', pod, '') | ('gone', None, '') | ('error', None, reason)."""
    status, data = rp("GET", f"/pods/{pod}", timeout=timeout)
    if status == 200 and isinstance(data, dict):
        return "ok", data, ""
    if status == 404:
        return "gone", None, ""
    return "error", None, f"GET pod: HTTP {status} {data}"


def pod_is_gone(pod: str, timeout: float = 30) -> tuple[bool, str]:
    kind, p, err = get_pod(pod, timeout)
    if kind == "gone" or (p and str(p.get("status", "")).upper() == "TERMINATED"):
        return True, ""
    return False, err or f"status {p.get('status') if p else '?'}"


def create_pod(name: str, stop_after_min: float, env: dict | None = None) -> dict:
    """Create a pod on the network volume, trying each GPU in scriptgen.json `gpus` in order.
    Returns {id, gpu, cost_per_hr, created}. The pod id is saved before anything else can fail."""
    cfg = config()
    if not cfg.get("volume_id"):
        raise PodError("config", "scriptgen.json volume_id is empty; create the network volume in the RunPod "
                                 "console, put its id there, then run `studio.py explain pod-setup` once")
    key_pub = Path(os.path.expanduser(cfg["ssh_key"] + ".pub"))
    if not key_pub.exists():
        raise PodError("config", f"SSH public key {key_pub} not found")
    stop_at = (datetime.now(timezone.utc) + timedelta(minutes=stop_after_min)).strftime("%Y-%m-%dT%H:%M:%SZ")
    tried = []
    for gpu in cfg["gpus"]:
        body = {"name": name, "image": cfg["image"], "cloud": cfg["cloud"], "disk": cfg["container_disk_gb"],
                "gpu": {"id": gpu, "count": 1}, "ports": ["22/tcp"], "startSsh": True, "stopAt": stop_at,
                "networkVolumeId": cfg["volume_id"], "volumeMountPath": cfg["volume_mount"],
                "env": {"PUBLIC_KEY": key_pub.read_text(encoding="utf-8").strip(),
                        "HF_HOME": f"{cfg['volume_mount']}/hf", **(env or {})}}
        status, data = rp("POST", "/pods", body, timeout=cfg["timeouts_s"]["create"])
        if status >= 500 or status == 0:
            # a gateway 5xx or a lost reply can come after RunPod created the pod: look before any retry
            found = find_by_name(name)
            if found is not None:
                status, data = 200, found
            elif status >= 500:  # nothing was created: one retry on the same GPU
                time.sleep(3)
                status, data = rp("POST", "/pods", body, timeout=cfg["timeouts_s"]["create"])
                if status >= 500 or status == 0:
                    found = find_by_name(name)
                    status, data = (200, found) if found is not None else (status, data)
            else:
                event("pod_failed", step="create", reason=f"reply lost and no pod named {name}")
                raise PodError("create", f"create reply lost ({data}) and no pod named {name} exists")
        if status in (401, 403):  # the key is wrong or lacks rights: every GPU would fail the same way
            event("pod_failed", step="create", reason=f"HTTP {status}")
            raise PodError("create", f"RunPod refused the key: HTTP {status} {str(data)[:200]}")
        if status in (200, 201) and isinstance(data, dict) and data.get("id"):
            pod = {"id": data["id"], "gpu": gpu, "cost_per_hr": data.get("costPerHr"),
                   "created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stop_at": stop_at}
            STATE_DIR.mkdir(exist_ok=True)
            POD_FILE.write_text(json.dumps(pod), encoding="utf-8")
            event("pod_started", **pod)
            return pod
        tried.append(f"{gpu}: HTTP {status} {str(data)[:200]}")
    event("pod_failed", step="create", reason=" | ".join(tried)[:600])
    raise PodError("create", "no GPU could be created: " + " | ".join(tried))


def find_by_name(name: str) -> dict | None:
    """The live pod with this name, after a create whose reply was lost. None when the list says there is
    none; a PodError when the list itself cannot be read (then nobody can say whether a pod bills)."""
    status, data = rp("GET", "/pods", timeout=15)
    pods = data if isinstance(data, list) else (data or {}).get("pods") if isinstance(data, dict) else None
    if status != 200 or pods is None:
        event("pod_failed", step="create", reason=f"create reply lost and pod list unreadable: HTTP {status}")
        raise PodError("create", f"create reply lost and the pod list is unreadable (HTTP {status} {str(data)[:200]}); "
                                 f"check the RunPod console for pod {name}")
    live = [p for p in pods if isinstance(p, dict) and p.get("name") == name
            and str(p.get("desiredStatus", p.get("status", ""))).upper() != "TERMINATED"]
    return live[0] if live else None


def wait_ssh(pod: str) -> tuple[str, int]:
    """(host, port) once the pod maps port 22, polled every 10 s up to timeouts_s.ssh_ready."""
    limit = config()["timeouts_s"]["ssh_ready"]
    end, last = time.time() + limit, ""
    while time.time() < end:
        kind, p, err = get_pod(pod)
        if kind == "ok" and p and p.get("publicIp") and p.get("portMappings"):
            port = p["portMappings"].get("22") or p["portMappings"].get(22)
            if port:
                return p["publicIp"], int(port)
        last = err or (f"status {p.get('desiredStatus')}" if p else kind)
        time.sleep(10)
    raise PodError("ssh", f"no SSH address after {limit} s (last: {last})")


def ssh_base(host: str, port: int) -> list[str]:
    key = os.path.expanduser(config()["ssh_key"])
    return ["ssh", "-i", key, "-p", str(port), "-o", "StrictHostKeyChecking=no", "-o", f"UserKnownHostsFile={os.devnull}",
            "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=30", "-o", "LogLevel=ERROR", f"root@{host}"]


def ssh_run(host: str, port: int, command: str, step: str, timeout: float, stdin: str | None = None) -> str:
    """Run one remote command; returns stdout. A non-zero exit or a timeout is a PodError with the stderr tail.
    Only a connect failure is retried (exit 255 within CONNECT_S, sshd not up yet): a connection that drops
    mid-command is a failure, so a generation never runs twice on one pod."""
    last = ""
    for attempt in range(4):
        t0 = time.time()
        try:
            r = subprocess.run(ssh_base(host, port) + [command], input=stdin, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            raise PodError(step, f"timed out after {timeout:.0f} s") from None
        if r.returncode == 255 and attempt < 3 and time.time() - t0 < CONNECT_S:  # could not connect yet
            last = r.stderr.strip()[-300:]
            time.sleep(10)
            continue
        if r.returncode:
            raise PodError(step, f"exited {r.returncode}: {r.stderr.strip()[-800:]}")
        return r.stdout
    raise PodError(step, f"could not connect over SSH: {last}")


def scp_to(host: str, port: int, local: Path, remote: str, step: str) -> None:
    key = os.path.expanduser(config()["ssh_key"])
    cmd = ["scp", "-i", key, "-P", str(port), "-o", "StrictHostKeyChecking=no", "-o", f"UserKnownHostsFile={os.devnull}",
           "-o", "LogLevel=ERROR", "-r", str(local), f"root@{host}:{remote}"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if r.returncode:
        raise PodError(step, f"scp {local.name} exited {r.returncode}: {r.stderr.strip()[-500:]}")


def terminate(pod: str, reason: str) -> bool:
    """Terminate and confirm, at most TERMINATE_TRIES tries. True when RunPod confirms the pod gone.
    On False the pod id stays in pod.json for the next start, and stopAt stops the pod anyway."""
    last = ""
    for attempt in range(1, TERMINATE_TRIES + 1):
        status, data = rp("POST", f"/pods/{pod}/action", {"action": "terminate"}, timeout=15)
        detail = f"POST action: HTTP {status}"
        if status not in (200, 204, 404):
            d_status, d_data = rp("DELETE", f"/pods/{pod}", timeout=15)
            detail += f" {str(data)[:200]}; DELETE: HTTP {d_status} {str(d_data)[:200]}"
        confirm_until = time.time() + CONFIRM_S
        while time.time() < confirm_until:
            gone, last = pod_is_gone(pod, timeout=10)
            if gone:
                event("terminate_confirmed", pod=pod, reason=reason, attempt=attempt)
                if POD_FILE.exists() and json.loads(POD_FILE.read_text(encoding="utf-8")).get("id") == pod:
                    POD_FILE.unlink()
                return True
            time.sleep(5)
        event("terminate_unconfirmed", pod=pod, reason=reason, attempt=attempt, detail=detail, last=last)
    return False


def cleanup_stale() -> str | None:
    """Terminate a pod a crashed run left behind. Returns a line for the owner, or None if there was none."""
    if not POD_FILE.exists():
        return None
    pod = json.loads(POD_FILE.read_text(encoding="utf-8"))["id"]
    ok = terminate(pod, "stale: left by an earlier run")
    return (f"scriptgen: terminated pod {pod} left by an earlier run" if ok else
            f"scriptgen: terminate unconfirmed for pod {pod}; check the RunPod console")


def require_no_stale() -> None:
    """Before a new pod: terminate any pod a crashed run left, and refuse to create while one is unconfirmed,
    so pod.json never loses the id of a pod that may still bill."""
    msg = cleanup_stale()
    if msg:
        print(msg)
    if POD_FILE.exists():
        raise PodError("stale", msg or "pod.json holds an unconfirmed pod; check the RunPod console")


def seconds_and_cost(pod: dict) -> tuple[float, float | None]:
    started = datetime.fromisoformat(pod["created"])
    secs = (datetime.now(timezone.utc) - started).total_seconds()
    rate = pod.get("cost_per_hr")
    return round(secs, 1), (round(secs / 3600 * float(rate), 4) if rate else None)
