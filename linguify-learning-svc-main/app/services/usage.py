"""Records the tokens of every Gemini call, so the cost per assessment (thesis Section 4.10.5, Table 24) can be
measured instead of estimated. One JSON line per call in <service>/usage/llm_usage.jsonl:

    {"ts", "service", "role", "model", "prompt_tokens", "output_tokens", "thinking_tokens", "total_tokens",
     "estimated", ...context (session_id, part)}

The counts come from the response's usage_metadata (google-generativeai 0.8+). When it is missing, the tokens
are estimated from the text length (about 4 characters a token) and marked "estimated": true; such estimates
miss Gemini 2.5's hidden thinking tokens, so they understate the cost. Summarise with
tools/research/cost_report.py. The log holds no learner text.
"""
import json
import os
import threading
from datetime import datetime

SERVICE = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LOG_DIR = os.getenv("LLM_USAGE_DIR", os.path.join(os.path.dirname(__file__), "..", "..", "usage"))
_lock = threading.Lock()


def _count(meta, name):
    value = getattr(meta, name, None)
    return int(value) if value else 0


def log_usage(response, role, prompt_text=None, **context):
    """Appends one usage record; never raises (cost logging must not break an assessment)."""
    try:
        meta = getattr(response, "usage_metadata", None)
        if meta is not None and _count(meta, "total_token_count"):
            prompt, output, total = (_count(meta, "prompt_token_count"), _count(meta, "candidates_token_count"),
                                     _count(meta, "total_token_count"))
            # Gemini 2.5 bills hidden "thinking" tokens as output; SDKs without thoughts_token_count still
            # include them in the total, so they are the remainder
            thinking = _count(meta, "thoughts_token_count") or max(0, total - prompt - output)
            record = {"prompt_tokens": prompt, "output_tokens": output, "thinking_tokens": thinking,
                      "total_tokens": total, "estimated": False}
        else:
            try:
                out = response.text or ""
            except Exception:
                out = ""
            p, o = len(prompt_text or "") // 4, len(out) // 4
            record = {"prompt_tokens": p, "output_tokens": o, "thinking_tokens": 0, "total_tokens": p + o,
                      "estimated": True}
        tag = os.getenv("LLM_USAGE_TAG")  # research scripts set "research", so reports can leave them out
        if tag:
            context = {**context, "tag": tag}
        record = {"ts": datetime.utcnow().isoformat() + "Z", "service": SERVICE, "role": role,
                  "model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"), **record,
                  **{k: v for k, v in context.items() if v is not None}}
        os.makedirs(LOG_DIR, exist_ok=True)
        with _lock, open(os.path.join(LOG_DIR, "llm_usage.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    except Exception as e:
        print(f"[usage] not logged: {e}")
