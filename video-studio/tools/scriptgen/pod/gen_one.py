"""Runs ON the RunPod pod: one brief in on stdin, N script samples out on stdout as JSON lines.

  /workspace/venv/bin/python /workspace/scriptgen/gen_one.py < request.json

request.json: {"messages": [system, user], "base": "google/gemma-3-12b-it", "adapter_path": "...",
               "samples": 3, "seed": 1000, "sampling": {...}}
Each output line: {"n", "seed", "text", "new_tokens", "ended"}. Progress goes to stderr.

Lifted from PraxisMOE .context/4-scratchpad/reels_gen_pod.py (generate, eos_ids) and train/sft.py
(load_model, TEMPLATE_KWARGS), the code that produced the 2026-12-12 ledger samples. The prompt is
repeated `samples` times in one batch under one seed, so `seed` is shared and `n` tells them apart.
Uploaded to the network volume by `studio.py explain pod-setup`; the base model is read offline from
HF_HOME on the volume.
"""
import json
import sys
import time

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

TEMPLATE_KWARGS = {"enable_thinking": False}   # same as training (train/sft.py)


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


def load_model(model_id: str):
    kwargs: dict = {"torch_dtype": torch.bfloat16}
    if "gemma-3" in model_id.lower():
        kwargs["attn_implementation"] = "eager"
    return AutoModelForCausalLM.from_pretrained(model_id, **kwargs)


def eos_ids(model, tok) -> set:
    e = model.generation_config.eos_token_id
    ids = set(e if isinstance(e, list) else [e])
    ids.add(tok.eos_token_id)
    return {i for i in ids if i is not None}


def main() -> None:
    req = json.loads(sys.stdin.read())
    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(req["base"], padding_side="left")
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    base = load_model(req["base"]).to("cuda").eval()
    model = PeftModel.from_pretrained(base, req["adapter_path"]).eval()
    log(f"loaded in {time.time() - t0:.0f} s")
    text = tok.apply_chat_template(req["messages"], tokenize=False, add_generation_prompt=True, **TEMPLATE_KWARGS)
    enc = tok([text] * req["samples"], return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
    torch.manual_seed(req["seed"])
    t1 = time.time()
    with torch.no_grad():
        out = model.generate(**enc, **req["sampling"], pad_token_id=tok.pad_token_id)
    stops = eos_ids(model, tok)
    for k, seq in enumerate(out[:, enc["input_ids"].shape[1]:]):
        ids = seq.tolist()
        print(json.dumps({"n": k, "seed": req["seed"], "text": tok.decode(seq, skip_special_tokens=True).strip(),
                          "new_tokens": sum(1 for t in ids if t != tok.pad_token_id),
                          "ended": any(t in ids for t in stops)}, ensure_ascii=False), flush=True)
    log(f"generated {req['samples']} in {time.time() - t1:.0f} s")


if __name__ == "__main__":
    main()
