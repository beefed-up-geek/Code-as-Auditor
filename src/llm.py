"""LLM factory: forward an ``llm.<role>`` config block to ``ChatOpenAI``.

Any OpenAI-compatible endpoint is reachable by setting ``base_url`` and, if needed,
``api_key_env`` in the same block.
"""

from __future__ import annotations

import os
from typing import Any, Dict

from langchain_openai import ChatOpenAI


def build_llm(cfg: Dict[str, Any]) -> ChatOpenAI:
    cfg = dict(cfg or {})
    if "model" not in cfg:
        raise ValueError("llm config requires 'model'")
    cfg = {k: v for k, v in cfg.items() if v is not None}
    key_env = cfg.pop("api_key_env", None)
    if key_env:
        key = os.getenv(key_env)
        if not key:
            raise ValueError(f"Environment variable {key_env!r} is not set")
        cfg["api_key"] = key
    elif cfg.get("api_key") in ("", "your api key"):
        cfg.pop("api_key")
    return ChatOpenAI(**cfg)
