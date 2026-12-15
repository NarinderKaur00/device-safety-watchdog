"""
The LLM client — the ONE place the whole system talks to the AI.

It uses an OpenAI-COMPATIBLE API, so the exact same code works with:
  - Ollama   (local, private)   LLM_PROVIDER=ollama
  - Groq     (free, fast cloud) LLM_PROVIDER=groq
  - OpenAI   (paid cloud)       LLM_PROVIDER=openai
  - Gemini   (free cloud)       LLM_PROVIDER=gemini

Switch providers by editing .env (LLM_PROVIDER / LLM_API_KEY / LLM_MODEL) — no
code change. See config.py for how the provider maps to a base URL.
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from openai import OpenAI

import config


class LLMError(RuntimeError):
    """Raised when the AI cannot be reached or returns bad output."""


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    # api_key must be non-empty even for local Ollama (it ignores it).
    return OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY or "x",
                  timeout=180, max_retries=3)


def _messages(system: str, user: str) -> list[dict]:
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def chat(system: str, user: str, temperature: float = 0.1) -> str:
    """Ask the AI a question and get back plain text."""
    try:
        resp = _client().chat.completions.create(
            model=config.LLM_MODEL, messages=_messages(system, user), temperature=temperature)
        return (resp.choices[0].message.content or "").strip()
    except Exception as exc:  # noqa: BLE001
        raise LLMError(f"LLM request failed ({config.LLM_PROVIDER} @ {config.LLM_BASE_URL}): {exc}") from exc


def _strip_fences(s: str) -> str:
    s = s.strip()
    if s.startswith("```"):
        parts = s.split("```")
        s = parts[1] if len(parts) > 1 else s
        if s.lstrip().lower().startswith("json"):
            s = s.lstrip()[4:]
    return s.strip()


def chat_json(system: str, user: str, temperature: float = 0.1) -> dict[str, Any]:
    """Like chat(), but returns parsed JSON (for structured agent outputs)."""
    messages = _messages(system, user)
    try:
        resp = _client().chat.completions.create(
            model=config.LLM_MODEL, messages=messages, temperature=temperature,
            response_format={"type": "json_object"})
        content = resp.choices[0].message.content or ""
    except Exception:  # provider may not support response_format -> retry plain
        try:
            resp = _client().chat.completions.create(
                model=config.LLM_MODEL, messages=messages, temperature=temperature)
            content = resp.choices[0].message.content or ""
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"LLM JSON request failed: {exc}") from exc
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        try:
            return json.loads(_strip_fences(content))
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"AI did not return valid JSON: {exc}") from exc


def chat_with_tools(system: str, user: str, tools: list[dict], tool_functions: dict,
                    max_turns: int = 4) -> tuple[str, list[dict]]:
    """Real tool calling: the LLM decides which tools to call; we run them and loop."""
    messages = _messages(system, user)
    call_log: list[dict] = []

    for _ in range(max_turns):
        try:
            resp = _client().chat.completions.create(
                model=config.LLM_MODEL, messages=messages, tools=tools, temperature=0.1)
        except Exception:  # noqa: BLE001
            return "", call_log

        msg = resp.choices[0].message
        if not msg.tool_calls:
            return (msg.content or ""), call_log

        messages.append({
            "role": "assistant", "content": msg.content or "",
            "tool_calls": [{"id": tc.id, "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                           for tc in msg.tool_calls],
        })
        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except Exception:  # noqa: BLE001
                args = {}
            fn = tool_functions.get(name)
            try:
                result = fn(**args) if fn else {"error": f"unknown tool {name}"}
            except Exception as exc:  # noqa: BLE001
                result = {"error": str(exc)}
            call_log.append({"tool": name, "args": args})
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "content": json.dumps(result, default=str)[:3000]})

    return "", call_log


def health_check() -> bool:
    """True if the configured LLM looks ready."""
    if config.LLM_PROVIDER == "ollama":
        import requests
        try:
            r = requests.get(f"{config.OLLAMA_BASE_URL}/api/tags", timeout=10)
            r.raise_for_status()
            names = [m["name"] for m in r.json().get("models", [])]
            base = config.LLM_MODEL.split(":")[0]
            return any(base in n for n in names)
        except Exception:  # noqa: BLE001
            return False
    # Cloud providers: ready if a key is configured.
    return bool(config.LLM_API_KEY and config.LLM_API_KEY != "x")


if __name__ == "__main__":
    print(f"Provider: {config.LLM_PROVIDER} | model: {config.LLM_MODEL} | base: {config.LLM_BASE_URL}")
    print("Healthy:", health_check())
    if health_check():
        print(chat("You are a helpful assistant.", "Say hello in 3 words."))
