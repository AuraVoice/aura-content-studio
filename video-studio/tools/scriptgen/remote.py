"""Everything about a draft pod that does not depend on who hosts it (SPEC-scriptgen,
BUG-scriptgen-runpod-v2-shape): config, events, SSH and scp, the stale-pod record, cost math, and the
choice of host.

A host is one module in this package, named by scriptgen.json `provider`, with three functions:
  create_pod(name, stop_after_min) -> {id, gpu, cost_per_hr, created, stop_at}   (calls remember())
  wait_ssh(pod_id) -> (host, port)      root SSH on a public host and port, key from scriptgen.json ssh_key
  terminate(pod_id, reason) -> bool     True only when the host confirms the pod gone (calls forget())
Each raises PodError with its step and cause. Only `runpod` exists today.
"""
from __future__ import annotations

import importlib
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from types import ModuleType

from explainer.common import STUDIO

CONFIG = STUDIO / "scriptgen.json"
STATE_DIR = STUDIO / ".scriptgen"
POD_FILE = STATE_DIR / "pod.json"
EVENTS = STATE_DIR / "events.jsonl"
CONNECT_S = 25          # ssh ConnectTimeout is 20 s: a 255 after this was a drop, not a connect failure
PROVIDER_API = ("create_pod", "wait_ssh", "terminate")


class PodError(Exception):
    """A pod step failed. `step` is config, create, ssh, generate, setup or stale; the message keeps the cause."""

    def __init__(self, step: str, msg: str):
        super().__init__(f"{step}: {msg}")
        self.step = step


def config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def event(kind: str, **fields) -> None:
    STATE_DIR.mkdir(exist_ok=True)
    with EVENTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "event": kind, **fields}) + "\n")


def provider(name: str | None = None) -> ModuleType:
    """The host module named by scriptgen.json `provider` (or `name`), checked for the three functions."""
    name = name or config().get("provider")
    if not name or not str(name).isidentifier():
        raise PodError("config", f"scriptgen.json provider must name a module in tools/scriptgen/ (got {name!r})")
    try:
        mod = importlib.import_module(f"{__package__}.{name}")
    except ModuleNotFoundError as e:
        raise PodError("config", f"no provider module scriptgen/{name}.py ({e})") from e
    missing = [f for f in PROVIDER_API if not callable(getattr(mod, f, None))]
    if missing:
        raise PodError("config", f"provider {name} lacks {', '.join(missing)}")
    return mod


# --- the stale-pod record: a pod id stays here until its host confirms it gone ---

def remember(pod: dict, provider_name: str) -> None:
    STATE_DIR.mkdir(exist_ok=True)
    POD_FILE.write_text(json.dumps({**pod, "provider": provider_name}), encoding="utf-8")


def forget(pod_id: str) -> None:
    if POD_FILE.exists() and json.loads(POD_FILE.read_text(encoding="utf-8")).get("id") == pod_id:
        POD_FILE.unlink()


def cleanup_stale() -> str | None:
    """Terminate a pod a crashed run left behind. Returns a line for the owner, or None if there was none."""
    if not POD_FILE.exists():
        return None
    rec = json.loads(POD_FILE.read_text(encoding="utf-8"))
    pod, host = rec["id"], rec["provider"]
    ok = provider(host).terminate(pod, "stale: left by an earlier run")
    return (f"scriptgen: terminated pod {pod} left by an earlier run" if ok else
            f"scriptgen: terminate unconfirmed for pod {pod}; check the {host} console")


def require_no_stale() -> None:
    """Before a new pod: terminate any pod a crashed run left, and refuse to create while one is unconfirmed,
    so pod.json never loses the id of a pod that may still bill."""
    msg = cleanup_stale()
    if msg:
        print(msg)
    if POD_FILE.exists():
        host = json.loads(POD_FILE.read_text(encoding="utf-8"))["provider"]
        raise PodError("stale", msg or f"pod.json holds an unconfirmed pod; check the {host} console")


def seconds_and_cost(pod: dict) -> tuple[float, float | None]:
    started = datetime.fromisoformat(pod["created"])
    secs = (datetime.now(timezone.utc) - started).total_seconds()
    rate = pod.get("cost_per_hr")
    return round(secs, 1), (round(secs / 3600 * float(rate), 4) if rate else None)


# --- SSH, the same for every host ---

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


def scp_to(host: str, port: int, local, remote: str, step: str) -> None:
    key = os.path.expanduser(config()["ssh_key"])
    cmd = ["scp", "-i", key, "-P", str(port), "-o", "StrictHostKeyChecking=no", "-o", f"UserKnownHostsFile={os.devnull}",
           "-o", "LogLevel=ERROR", "-r", str(local), f"root@{host}:{remote}"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if r.returncode:
        raise PodError(step, f"scp {local.name} exited {r.returncode}: {r.stderr.strip()[-500:]}")
