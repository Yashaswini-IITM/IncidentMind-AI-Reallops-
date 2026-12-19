"""OpenAI access (embeddings + JSON chat) and the deterministic demo-mode embedding."""
import hashlib
import json
import math
import re
from collections import Counter

from flask import current_app

_STOP = set("a an the and or of to in on for with is are was were be been it this that at by from as but not no we our".split())


class LLMError(Exception):
    pass


def mode():
    return "openai" if current_app.config.get("OPENAI_API_KEY") else "demo"


def model_tag():
    cfg = current_app.config
    if mode() == "openai":
        return f"openai:{cfg['OPENAI_EMBED_MODEL']}:{cfg['EMBED_DIM']}"
    return f"demo-hash:{cfg['EMBED_DIM']}"


def _normalize(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


_SYNONYMS = {"db": "database", "dbs": "database", "conn": "connection", "conns": "connection", "oom": "memory", "5xx": "error"}


def _stem(w):
    w = _SYNONYMS.get(w, w)
    if w[:-1].isdigit() and w.endswith("s"):  # "503s" -> "503"
        return w[:-1]
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def demo_embed(text, dim):
    """Deterministic feature-hashing embedding (unigrams + bigrams). Not semantic; keyword-overlap based."""
    words = [_stem(w) for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in _STOP and len(w) > 1]
    counts = Counter(words + [f"{a}_{b}" for a, b in zip(words, words[1:])])
    vec = [0.0] * dim
    for tok, c in counts.items():
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        vec[h % dim] += (1 if (h >> 64) & 1 else -1) * (1 + math.log(c))
    return _normalize(vec)


def _client():
    try:
        from openai import OpenAI
    except ImportError:
        raise LLMError("The openai package is not installed (pip install openai)")
    return OpenAI(api_key=current_app.config["OPENAI_API_KEY"], timeout=40, max_retries=1)


def embed_many(texts):
    if not texts:
        return []
    cfg = current_app.config
    texts = [(t or " ")[:6000] for t in texts]
    if mode() == "demo":
        return [demo_embed(t, cfg["EMBED_DIM"]) for t in texts]
    out = []
    try:
        client = _client()
        for i in range(0, len(texts), 64):
            r = client.embeddings.create(model=cfg["OPENAI_EMBED_MODEL"], input=texts[i:i + 64], dimensions=cfg["EMBED_DIM"])
            out += [_normalize(d.embedding) for d in r.data]
    except LLMError:
        raise
    except Exception as exc:
        raise LLMError(f"OpenAI embedding request failed: {exc}") from exc
    return out


def chat_json(system, messages, max_tokens=1400):
    """Ask the chat model for a single JSON object."""
    try:
        r = _client().chat.completions.create(
            model=current_app.config["OPENAI_CHAT_MODEL"], temperature=0.2, max_tokens=max_tokens,
            response_format={"type": "json_object"}, messages=[{"role": "system", "content": system}] + messages)
        data = json.loads(r.choices[0].message.content)
    except LLMError:
        raise
    except Exception as exc:
        raise LLMError(f"OpenAI chat request failed: {exc}") from exc
    if not isinstance(data, dict):
        raise LLMError("OpenAI returned an unexpected response format")
    return data
