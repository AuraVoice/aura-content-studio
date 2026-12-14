---
spec: BUG-scriptgen-runpod-v2-shape
status: in_progress
owner_repos: [aura-content-studio (video-studio/tools/scriptgen/)]
arch_docs: [ARCH-video-studio.md]
profile: Resilient
created: 2026-12-13
---

# BUG: every scriptgen pod run would fail at create, and the SSH and cost reads match no RunPod field

## 0. Evidence (before any theory)

No pod run has happened yet (SPEC-scriptgen was never run live). Evidence is the live RunPod API, probed
2026-12-13 with requests that cannot create a pod; full output in
the runpod-api-probe run (log deleted at the owner's request 2026-12-13; results recorded here).

- `GET https://api.runpod.io/v2/pods` (the host and version `runpod.py:22` uses): the one pod on the
  account (`cp4v5iszat19ep`, `net_turquoise_manatee`, EXITED, not made by scriptgen) has keys `actions,
  args, cloud, cost, createdAt, cudaVersion, dataCenterId, disk, env, globalNetworking, gpu, id, image,
  locked, mounts, name, ports, registry, restarts, runtime, ssh, startedAt, status, stopAt, tags,
  template`. No `publicIp`, `portMappings`, `costPerHr` or `desiredStatus`.
- `POST /v2/pods` with our body's volume fields and an unplaceable GPU: `422 additional properties
  'networkVolumeId', 'volumeMountPath' not allowed`. The same body with `mounts: {network: [{volumeId,
  path}]}` passes validation (next error was about `stopAt`). Pod list after: unchanged, nothing created.
- `POST /v2/pods/<fake>/action` and `DELETE /v2/pods/<fake>`: both `404 pod not found` (an unknown
  route answers `The requested path was not found`), so the terminate route exists.
- RunPod docs (`docs.runpod.io/api-reference-v2/pods/get-a-pod.md`, `create-a-pod.md`, OpenAPI 2.0.0,
  "REST API v1 is deprecated and no longer available"): SSH is `ssh.direct {host, port, username}`
  (null until RUNNING and only with `22/tcp`), status is `status`, hourly price is `cost`; network volumes
  mount through `mounts.network[{volumeId, path}]` and must be in the pod's data center; placement
  "doesn't fall back: retry on 400 or 403 with a different GPU or data center. Never retry 422."

## 1. Taxonomy (the class: v1 field names sent to or read from the v2 API)

| Shape | Example | Today | Wanted | Fix must fire? |
|---|---|---|---|---|
| reported: SSH address | `wait_ssh` reads `publicIp`, `portMappings` (`runpod.py:158`) | never true, times out after 360 s on a billing pod | read `status == RUNNING` and `ssh.direct.host/port` | yes |
| sibling: create body | `networkVolumeId`, `volumeMountPath` (`runpod.py:105`) | 422 on every GPU; every draft falls back to `writer: claude`; pod-setup crashes with a traceback | `mounts.network: [{volumeId, path}]`, created | yes |
| sibling: volume data center | volume in one DC, scheduler picks another | not handled | `dataCenterIds: [<volume dataCenter>]` from `GET /v2/network-volumes/{id}`; a wrong id fails at config with the HTTP reason | yes |
| sibling: cost | `costPerHr` (`runpod.py:127`, `:250`) | `cost_usd: None` in the ledger and pod-setup line | `cost` | yes |
| sibling: 422 | body wrong | tries every GPU, same 422 each | stop at once with the validation errors | yes |
| sibling: 403 | placement refused on one GPU | stops all GPUs as "key refused" | next GPU (docs); 401 still stops at once | yes |
| sibling: pod-setup create failure | `create_pod` raises before the `try` (`draft.py:194`) | Python traceback | `explain: pod-setup: FAILED at PodError: create: ...`, exit 1 | yes |
| sibling: terminate order | `POST /pods/{id}/action` then `DELETE` | works, but DELETE is the documented call | `DELETE` first, action as fallback, same confirm loop | yes |
| sibling: 402, 409, 413, 429 on create | no balance, tier limit, rate limit | 402/409/413 try every GPU; 429 next GPU | stop at once with reason; 429 waits Retry-After, same GPU once | yes |
| new: provider seam | owner switches host later | RunPod names in draft, gate, bot | `remote.provider()` from `scriptgen.json` `provider` | yes |
| near miss: pod gone | `status == TERMINATED` or 404 (`runpod.py:85`) | already v2 field | unchanged | MUST NOT |
| near miss: find_by_name | name match on live pods (`runpod.py:148`) | works on v2 through its `status` fallback | same behaviour: the v1 `desiredStatus` read is dropped (no v1 shims); v2 pods carry only `status` (probe log, live pod keys) | MUST NOT change behaviour |
| near miss: `/redo`, `explain run`, promo | never call RunPod | unchanged | unchanged | MUST NOT |

Sibling check across `repos`: Aura, Aura-Desktop and Aura-Web have no RunPod code (grep for
`runpod.io|costPerHr|portMappings`: no files). PraxisMOE, the source of the lifted code, is not on this
PC at `C:/Users/varun/MobileApps/PraxisMOE` and is read only; its copy likely has the same v1 names.

## 2. ASCII block diagram of the failing path

```
 explain draft / pod-setup
        |
        v
 create_pod  POST /v2/pods {networkVolumeId, volumeMountPath}  --X 422 on every GPU
        |                                                         (draft: writer claude; setup: traceback)
        v
 wait_ssh    GET /v2/pods/{id}  reads publicIp, portMappings    --X never present: 360 s, then terminate
        |
        v
 ssh_run / scp (host, port)
        |
        v
 terminate   POST /action, DELETE fallback, confirm by status   (works)
        |
        v
 seconds_and_cost  reads costPerHr                               --X None in ledger
```

## 3. The story and the root cause

The scriptgen code was lifted from PraxisMOE scripts written against RunPod's v1 REST API, where pods had
`publicIp`, `portMappings`, `costPerHr` and a `networkVolumeId` create field. RunPod retired v1; the code
already calls the v2 host (`api.runpod.io/v2`) but still uses v1 field names. The first call that would
fail is create: v2 rejects the unknown volume fields with 422, so every draft falls back to Claude and
pod-setup dies with a traceback. If only that were fixed, the pod would start and bill while `wait_ssh`
polls for fields that do not exist, then give up after 6 minutes. A one-line fix of `wait_ssh` alone
covers the reported shape and leaves create, cost and the error handling on v1 assumptions.

Root cause: `video-studio/tools/scriptgen/runpod.py:103-108` (create body), `:123` (403 treated as a key
error, 422 not stopped), `:127` and `:250` (`costPerHr`), `:158-162` (`publicIp`, `portMappings`,
`desiredStatus`); `draft.py:194` (create outside the setup `try`).

## 4. Fix design

Approved by Varun 2026-12-13, with two additions: map every call to RunPod's current v2 docs and their
stated recommendations, and keep the pod host swappable ("just in case I switch, not very likely").

Docs read (second round, 2026-12-13): `get-a-network-volume.md` (`dataCenter` key),
`trigger-a-pod-state-transition.md` (`POST /v2/pods/{id}/action` accepts `terminate`, 204, "equivalent
to `DELETE /v2/pods/{id}`"), `create-a-pod.md` status table (400 next candidate, 401 auth, 402 no
balance, 403 skip candidate, 409 tier limit, 413 too large, 422 never retry, 429 back off on
`Retry-After`, 5xx retry same candidate; `startSsh` injects account keys "unless the request already sets"
`PUBLIC_KEY`; `stopAt` STOPS the pod, it does not terminate it), `rate-limits.md` (Retry-After on 429;
never retry a create POST without listing first). GPU ids could not be checked: this key lacks
`catalog:read` (403); a wrong id answers 400 and moves to the next GPU, reason kept.

- **Provider seam.** `scriptgen/remote.py` holds everything that is not RunPod: `PodError`, `config`,
  `event`, SSH and scp, the `pod.json` stale-pod record, cost math, and `provider()`, which imports
  `scriptgen.<scriptgen.json provider>` and checks it has `create_pod`, `wait_ssh`, `terminate`. A host is
  one module with those three functions that hands back root SSH on a public host and port. `pod.json`
  records the provider, so a stale pod is terminated by the host that made it. Only RunPod exists; no
  second provider is built.
- `create_pod`: body uses `mounts: {network: [{volumeId, path}]}` and `dataCenterIds: [dc]`, where `dc`
  comes from one `GET /v2/network-volumes/{volume_id}` (any error: PodError `config` with the reason,
  before a pod exists). Per the docs table: 400 and 403 move to the next GPU; 401, 402, 409, 413, 422
  stop at once with RunPod's reason; 429 waits `Retry-After` (capped 60 s) and retries the same GPU once;
  5xx and a lost reply keep today's list-by-name-before-retry. `env.PUBLIC_KEY` stays (the documented
  override of the account keys), with `startSsh: true`. Price from `cost`.
- `wait_ssh`: ready when `status == RUNNING` and `ssh.direct` has `host` and `port`. `ERROR`,
  `TERMINATED` or 404 end the wait at once with that status. `EXITED` keeps polling (restart policy).
- `terminate`: `DELETE /v2/pods/{id}` first (the documented terminate), the action route as fallback,
  confirm by 404 or `TERMINATED`. Still 3 tries. A 429 is not waited out inside terminate: the action call
  is the second request and the next try a third, so each try stays about 15 + 15 + 60 s and 3 tries
  under 5 min (stale cleanup runs at bot start and must not block it long).
- `seconds_and_cost`: unchanged math in `remote.py`, the rate now from `cost`.
- `cmd_pod_setup`: `create_pod` inside the error path, so a create failure prints one line and exits 1.
- No shims for v1 fields, no silent catches.
- `stopAt` stops, not terminates: a pod whose terminate went unconfirmed stops at 30 min (GPU billing
  ends) but keeps its record and container disk until the next start's stale cleanup terminates it.
  ARCH and SPEC-scriptgen wording is corrected to say "stops".

| Call | Profile | Timeout | Retries | Fallback | Cancellation |
|---|---|---|---|---|---|
| GET network volume (new) | Resilient (part of create) | 15 s | 0 | writer claude, reason kept | Ctrl+C |
| create pod | Resilient | 60 s | next GPU on 400/403; 401, 402, 409, 413, 422 stop; 429 waits Retry-After (60 s cap), same GPU once; 5xx lists by name, then 1 retry | writer claude | Ctrl+C during the create POST runs no terminate (create sits before the `try`, as before this fix); the id is in `pod.json` only once the reply arrives, and `stopAt` stops a pod created by a lost reply |
| wait for SSH | Resilient | 360 s | poll 10 s; stop early on ERROR, TERMINATED or 404; EXITED keeps polling | terminate, writer claude | Ctrl+C runs terminate |
| terminate | Resilient | 15 s per call, 60 s confirm | 3 tries of DELETE then action; no Retry-After wait | pod id kept in `pod.json`; `stopAt` stops it | none |

- Latency and storage: before, create fails in about 1 s per GPU (never reaches a pod). After, one extra
  GET (about 0.3 s) per run; no new storage.

## 5. Reproduction

Test policy normal, but no test is written only to diagnose. Reproduced by inspection against the real
API: the runpod-api-probe run (log deleted at the owner's request 2026-12-13; results recorded here) (422 on the old fields, validation passes with
`mounts.network`, live pod keys without `publicIp`/`portMappings`/`costPerHr`).

After the fix (2026-12-13):
- the bugfix-runpod-v2-inspect run (log deleted at the owner's request 2026-12-13; results recorded here): 20 PASS, 0 FAIL. Real API: empty and fake
  volume ids stop at `config` before any create; the real EXITED pod `cp4v5iszat19ep` keeps polling and
  times out naming EXITED; a fake pod id ends the wait at once; DELETE on a fake id confirms gone. Faked
  replies: the docs' RUNNING example gives `195.26.233.3:34446` from `ssh.direct`; ERROR ends the wait;
  the create body has `mounts.network` and `dataCenterIds` and no v1 fields; `cost` lands in
  `cost_per_hr`; `pod.json` records the provider; 400 and 403 move to the next GPU; 401, 402, 409, 413,
  422 stop after one call; 429 retries the same GPU; 5xx lists by name and adopts the pod; an unknown
  provider is refused at `config`. Events went to a temp folder, not the real `events.jsonl`.
- the pod-setup-empty-volume run (log deleted at the owner's request 2026-12-13; results recorded here): `studio.py explain pod-setup` now prints
  `explain: pod-setup: FAILED at config: scriptgen.json volume_id is empty; ...`, exit 1, no traceback,
  no `pod.json`.
- the create-body-live-probe run (log deleted at the owner's request 2026-12-13; results recorded here) (after evaluator round 1): `create_pod`'s real
  body, with the code's own `stopAt` (now + 30 min), `dataCenterIds: ["CA-MTL-1"]`, `mounts.network` and
  an impossible GPU id, sent to the live API: `400 Network volume "zzfakevol000" not found`, so the body
  passed schema validation (stopAt format and every field accepted) and reached placement; pod list
  unchanged. Still unseen live: whether the create reply carries `cost`, and whether a fresh pod ever
  answers 404 on its first poll.
- Cleanup at the owner's request (2026-12-13): the stopped hand-made pod `cp4v5iszat19ep` was terminated
  (DELETE 204, then 404), the four run logs and two temp check folders were deleted, the `"runpod"`
  default for `pod.json` records without a provider was dropped (no such record ever existed: no pod has
  run), and bot.py's unconfirmed-terminate message names the configured provider.
- `python -m py_compile` on the five touched files, and `import bot`, `scriptgen.gate`,
  `scriptgen.draft`: clean; `bot.scriptgen_pod.cleanup_stale()` returns None (no stale pod).

## 6. Non-obvious edge cases

1. `ssh.direct` is null for a pod still `STARTING` even though `status` was polled; the wait keeps
   polling until both are true, never returns the proxy host (scp needs direct TCP).
2. A volume id typed with spaces or from another account: the volume GET returns 404 and the run fails at
   config with that reason, before any pod is created, so nothing bills.
3. `stopAt` must be in the future in RunPod's clock; ours is now + 30 min UTC, so a skewed PC clock of
   more than 30 min would fail create with 400 `stopAt must be in the future`; the reason is kept.

## 7. Cross-repo impact and deploy order

None. PraxisMOE is read only. No schema, no deploy. `SPEC-scriptgen.md` section 2 lines naming
`publicIp` and `costPerHr` are updated.

## 8. Acceptance criteria

- [x] Root cause fixed for every "must fire" row; every MUST NOT row unchanged.
- [ ] Symptom observed gone on the real surface: `explain pod-setup` reaches SSH and prints a cost
      (paid, needs the owner's volume id; "unverified" until then).
- [x] Existing suites for the touched files pass: there is no Python test suite under `video-studio/tools/`
      (Glob `test*.py`: none); compile, imports and the inspection log above stand in, recorded.
- [x] ARCH doc updated: ARCH-video-studio.md section 2 step 9 (provider seam, v2) and section 4 rows.
- [ ] `tej-core:evaluator` PASSED.
