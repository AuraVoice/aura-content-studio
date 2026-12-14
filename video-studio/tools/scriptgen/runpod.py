"""RunPod as the draft-pod host: create, wait for SSH, terminate (SPEC-scriptgen, BUG-scriptgen-runpod-v2-shape).

Mapped to RunPod REST API v2 (https://api.runpod.io/v2, OpenAPI 2.0.0; v1 is retired), read 2026-12-13:
  create     POST /v2/pods               body: gpu{id,count}, mounts.network[{volumeId,path}], dataCenterIds,
                                         ports, startSsh, stopAt, env            docs: pods/create-a-pod.md
  get        GET  /v2/pods/{id}          status, ssh.direct{host,port}, cost     docs: pods/get-a-pod.md
  volume     GET  /v2/network-volumes/{id}  dataCenter                           docs: network-volumes/get-a-network-volume.md
  terminate  DELETE /v2/pods/{id} (204); POST /v2/pods/{id}/action {"action":"terminate"} is the same call
                                                                                 docs: pods/trigger-a-pod-state-transition.md
Create status handling follows the docs' table: 400 and 403 try the next GPU; 401, 402, 409, 413, 422 stop;
429 waits Retry-After; 5xx and lost replies list pods by name before any retry (rate-limits.md: never retry a
create without listing first). stopAt only STOPS a pod; terminate is ours, and an unconfirmed one stays in
pod.json (remote.py) for the next start. The terminate loop is bounded so a down API cannot freeze the bot.
Lifted originally from PraxisMOE `runpod/budget.py` and `train_pod.py`, which used v1 names.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from explainer.common import load_env

from .remote import PodError, config, event, forget, remember

NAME = "runpod"
API = "https://api.runpod.io/v2"
TERMINATE_TRIES = 3
CONFIRM_S = 60          # per try: at most about 15 + 15 + 60 s, so 3 tries stay under 5 min
RETRY_AFTER_CAP_S = 60
NEXT_GPU = {400, 403}                   # docs: placement or pool refused for this candidate
STOP_NOW = {401, 402, 409, 413, 422}    # docs: every candidate would fail the same way
WAIT_DEAD = {"ERROR", "TERMINATED"}     # never gets SSH; EXITED may restart, so it keeps polling


def runpod_key() -> str:
    load_env()
    key = os.environ.get("RUNPOD_API_KEY")
    if not key:
        raise PodError("config", "RUNPOD_API_KEY is not set (.env at the repo root or the environment)")
    return key


def rp(method: str, path: str, body: dict | None = None, timeout: float = 30) -> tuple[int, object, dict]:
    """(status, parsed body or error text, headers). Status 0 means no HTTP reply; the text carries the cause."""
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Authorization", f"Bearer {runpod_key()}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(raw) if raw.strip() else None), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:500], dict(e.headers or {})
    except Exception as e:  # noqa: BLE001 - transport, TLS, torn read, non-JSON body: status 0 carries the cause
        return 0, f"{type(e).__name__}: {str(e)[:300]}", {}


def retry_after(headers: dict) -> float:
    try:
        return min(float(headers.get("Retry-After") or headers.get("retry-after") or 5), RETRY_AFTER_CAP_S)
    except ValueError:
        return 5.0


def get_pod(pod: str, timeout: float = 30) -> tuple[str, dict | None, str]:
    """('ok', pod, '') | ('gone', None, '') | ('error', None, reason)."""
    status, data, _ = rp("GET", f"/pods/{pod}", timeout=timeout)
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


def volume_data_center(volume_id: str) -> str:
    """The data center of the network volume; the pod must be placed there to mount it."""
    status, data, _ = rp("GET", f"/network-volumes/{volume_id}", timeout=15)
    if status == 200 and isinstance(data, dict) and data.get("dataCenter"):
        return data["dataCenter"]
    raise PodError("config", f"network volume {volume_id!r} could not be read: HTTP {status} {str(data)[:200]} "
                             "(check scriptgen.json volume_id against the RunPod console)")


def create_pod(name: str, stop_after_min: float, env: dict | None = None) -> dict:
    """Create a pod on the network volume, trying each GPU in scriptgen.json `gpus` in order.
    Returns {id, gpu, cost_per_hr, created, stop_at}. The pod id is saved before anything else can fail."""
    cfg = config()
    if not cfg.get("volume_id"):
        raise PodError("config", "scriptgen.json volume_id is empty; create the network volume in the RunPod "
                                 "console, put its id there, then run `studio.py explain pod-setup` once")
    key_pub = Path(os.path.expanduser(cfg["ssh_key"] + ".pub"))
    if not key_pub.exists():
        raise PodError("config", f"SSH public key {key_pub} not found")
    dc = volume_data_center(cfg["volume_id"])
    stop_at = (datetime.now(timezone.utc) + timedelta(minutes=stop_after_min)).strftime("%Y-%m-%dT%H:%M:%SZ")
    tried = []
    for gpu in cfg["gpus"]:
        body = {"name": name, "image": cfg["image"], "cloud": cfg["cloud"], "disk": cfg["container_disk_gb"],
                "gpu": {"id": gpu, "count": 1}, "dataCenterIds": [dc], "ports": ["22/tcp"],
                "startSsh": True, "stopAt": stop_at,
                "mounts": {"network": [{"volumeId": cfg["volume_id"], "path": cfg["volume_mount"]}]},
                # PUBLIC_KEY set here overrides the account's registered keys (create-a-pod.md, startSsh)
                "env": {"PUBLIC_KEY": key_pub.read_text(encoding="utf-8").strip(),
                        "HF_HOME": f"{cfg['volume_mount']}/hf", **(env or {})}}
        status, data, headers = rp("POST", "/pods", body, timeout=cfg["timeouts_s"]["create"])
        if status == 429:  # rate limited: wait as told, then the same GPU once
            time.sleep(retry_after(headers))
            status, data, headers = rp("POST", "/pods", body, timeout=cfg["timeouts_s"]["create"])
        if status >= 500 or status == 0:
            # a gateway 5xx or a lost reply can come after RunPod created the pod: look before any retry
            found = find_by_name(name)
            if found is not None:
                status, data = 200, found
            elif status >= 500:  # nothing was created: one retry on the same GPU
                time.sleep(3)
                status, data, _ = rp("POST", "/pods", body, timeout=cfg["timeouts_s"]["create"])
                if status >= 500 or status == 0:
                    found = find_by_name(name)
                    status, data = (200, found) if found is not None else (status, data)
            else:
                event("pod_failed", step="create", reason=f"reply lost and no pod named {name}")
                raise PodError("create", f"create reply lost ({data}) and no pod named {name} exists")
        if status in STOP_NOW:
            event("pod_failed", step="create", reason=f"{gpu}: HTTP {status}")
            raise PodError("create", f"RunPod refused the request: HTTP {status} {str(data)[:300]}")
        if status in (200, 201) and isinstance(data, dict) and data.get("id"):
            pod = {"id": data["id"], "gpu": gpu, "cost_per_hr": data.get("cost"),
                   "created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stop_at": stop_at,
                   "data_center": dc}
            remember(pod, NAME)
            event("pod_started", provider=NAME, **pod)
            return pod
        tried.append(f"{gpu}: HTTP {status} {str(data)[:200]}")  # NEXT_GPU, or anything unexpected
    event("pod_failed", step="create", reason=" | ".join(tried)[:600])
    raise PodError("create", "no GPU could be created: " + " | ".join(tried))


def find_by_name(name: str) -> dict | None:
    """The live pod with this name, after a create whose reply was lost. None when the list says there is
    none; a PodError when the list itself cannot be read (then nobody can say whether a pod bills)."""
    status, data, _ = rp("GET", "/pods", timeout=15)
    pods = data if isinstance(data, list) else (data or {}).get("pods") if isinstance(data, dict) else None
    if status != 200 or pods is None:
        event("pod_failed", step="create", reason=f"create reply lost and pod list unreadable: HTTP {status}")
        raise PodError("create", f"create reply lost and the pod list is unreadable (HTTP {status} {str(data)[:200]}); "
                                 f"check the RunPod console for pod {name}")
    live = [p for p in pods if isinstance(p, dict) and p.get("name") == name
            and str(p.get("status", "")).upper() != "TERMINATED"]
    return live[0] if live else None


def wait_ssh(pod: str) -> tuple[str, int]:
    """(host, port) once the pod is RUNNING with a direct SSH address, polled every 10 s up to
    timeouts_s.ssh_ready. A pod in ERROR, TERMINATED or gone ends the wait at once."""
    limit = config()["timeouts_s"]["ssh_ready"]
    end, last = time.time() + limit, ""
    while time.time() < end:
        kind, p, err = get_pod(pod)
        if kind == "gone":
            raise PodError("ssh", "the pod disappeared while waiting for SSH (404)")
        if kind == "ok":
            st = str(p.get("status", "")).upper()
            if st in WAIT_DEAD:
                raise PodError("ssh", f"pod is {st} while waiting for SSH")
            direct = (p.get("ssh") or {}).get("direct") or {}
            if st == "RUNNING" and direct.get("host") and direct.get("port"):
                return direct["host"], int(direct["port"])
            last = f"status {st}, direct ssh {'set' if direct else 'not yet'}"
        else:
            last = err
        time.sleep(10)
    raise PodError("ssh", f"no SSH address after {limit} s (last: {last})")


def terminate(pod: str, reason: str) -> bool:
    """Terminate and confirm, at most TERMINATE_TRIES tries. True when RunPod confirms the pod gone.
    On False the pod id stays in pod.json for the next start, and stopAt stops (not terminates) the pod."""
    last = ""
    for attempt in range(1, TERMINATE_TRIES + 1):
        status, data, _ = rp("DELETE", f"/pods/{pod}", timeout=15)
        detail = f"DELETE: HTTP {status}"
        # a 429 is not waited out here: the action call below is the second request and the next try a
        # third, which keeps each try at about 15 + 15 + 60 s so a stale cleanup never blocks bot start long
        if status not in (200, 204, 404):
            a_status, a_data, _ = rp("POST", f"/pods/{pod}/action", {"action": "terminate"}, timeout=15)
            detail += f" {str(data)[:200]}; action terminate: HTTP {a_status} {str(a_data)[:200]}"
        confirm_until = time.time() + CONFIRM_S
        while time.time() < confirm_until:
            gone, last = pod_is_gone(pod, timeout=10)
            if gone:
                event("terminate_confirmed", provider=NAME, pod=pod, reason=reason, attempt=attempt)
                forget(pod)
                return True
            time.sleep(5)
        event("terminate_unconfirmed", provider=NAME, pod=pod, reason=reason, attempt=attempt, detail=detail, last=last)
    return False
