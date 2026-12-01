"""离线 LLM 调用：Claude Code 环境优先（Anthropic Messages），兼容 OpenAI。"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass


class LLMError(RuntimeError):
    pass


class MissingKey(LLMError):
    pass


class AuthError(LLMError):
    pass


@dataclass
class Provider:
    name: str  # anthropic | openai
    base: str
    model: str
    token: str = ""
    api_key: str = ""

    def label(self) -> str:
        return f"{self.name}:{self.model}"


def _base_endpoint(base: str) -> str:
    base = base.rstrip("/")
    return base


def resolve_provider(provider: str = "auto", model: str | None = None) -> Provider:
    provider = (provider or "auto").lower()
    anthropic_token = os.environ.get("ANTHROPIC_AUTH_TOKEN", "").strip()
    anthropic_base = os.environ.get("ANTHROPIC_BASE_URL", "").strip()
    openai_key = os.environ.get("PET_LLM_API_KEY", "").strip()
    openai_base = os.environ.get("PET_LLM_BASE_URL", "").strip()

    if provider in ("auto", "anthropic") and anthropic_token and anthropic_base:
        m = (
            model
            or os.environ.get("ANTHROPIC_DEFAULT_SONNET_MODEL", "").strip()
            or os.environ.get("ANTHROPIC_DEFAULT_OPUS_MODEL", "").strip()
            or "claude-sonnet-4-5"
        )
        return Provider("anthropic", anthropic_base, m, token=anthropic_token)
    if provider in ("auto", "openai") and openai_key:
        m = model or os.environ.get("PET_LLM_MODEL", "").strip() or "qwen3.8-flash"
        b = openai_base or "https://dashscope.aliyuncs.com/compatible-mode/v1"
        return Provider("openai", b, m, api_key=openai_key)
    raise MissingKey(
        "未找到可用的 LLM 凭据：可设置 PET_LLM_API_KEY（OpenAI 兼容），"
        "或在 Claude Code 环境中使用 ANTHROPIC_AUTH_TOKEN + ANTHROPIC_BASE_URL。"
    )


def _parse_json(text: str) -> object:
    """从模型输出里取第一个完整 JSON 对象。

    strict=False：容忍字符串里的裸换行等控制字符；
    raw_decode：忽略多余尾大括号（`]}}`）或 JSON 后的说明文字，避免整 Part 失败。
    """
    s = text.strip()
    s = s.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    start = s.find("{")
    if start < 0:
        raise json.JSONDecodeError("未找到 JSON 对象", s, 0)
    obj, _ = json.JSONDecoder(strict=False).raw_decode(s, start)
    return obj


def _post(
    provider: Provider, prompt: str, max_tokens: int, temperature: float, timeout: float
) -> tuple[str, dict]:
    import httpx

    if provider.name == "anthropic":
        base = _base_endpoint(provider.base)
        url = base + ("/messages" if base.endswith("/v1") else "/v1/messages")
        headers = {
            "content-type": "application/json",
            "anthropic-version": "2023-06-01",
            "x-api-key": provider.token,
            "authorization": f"Bearer {provider.token}",
        }
        body = {
            "model": provider.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
    else:
        base = _base_endpoint(provider.base)
        url = base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")
        headers = {
            "content-type": "application/json",
            "authorization": f"Bearer {provider.api_key}",
        }
        body = {
            "model": provider.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
    try:
        resp = httpx.post(url, headers=headers, json=body, timeout=timeout)
    except httpx.HTTPError as exc:
        # 超时/连接中断按可重试错误处理
        raise LLMError(f"LLM 请求失败：{type(exc).__name__}") from exc
    if resp.status_code in (401, 403):
        raise AuthError(f"LLM 鉴权失败（HTTP {resp.status_code}）")
    if resp.status_code >= 400:
        raise LLMError(f"LLM HTTP {resp.status_code}: {resp.text[:300]}")
    try:
        data = resp.json()
    except ValueError as exc:
        raise LLMError(f"LLM 响应不是 JSON（HTTP {resp.status_code}）") from exc
    if provider.name == "anthropic":
        chunks = data.get("content") or []
        text = "".join(str(c.get("text", "")) for c in chunks if c.get("type") == "text")
        usage = data.get("usage") or {}
        usage = {
            "prompt_tokens": usage.get("input_tokens", 0),
            "completion_tokens": usage.get("output_tokens", 0),
        }
    else:
        text = str((data.get("choices") or [{}])[0].get("message", {}).get("content", ""))
        usage = data.get("usage") or {}
    return text, usage


def chat_text(
    provider: Provider,
    prompt: str,
    *,
    max_tokens: int = 1200,
    temperature: float = 0.2,
    retry: int = 3,
    timeout: float = 60.0,
) -> tuple[str, dict]:
    last: Exception | None = None
    for attempt in range(max(0, retry) + 1):
        try:
            return _post(provider, prompt, max_tokens, temperature, timeout)
        except AuthError:
            raise
        except (LLMError, OSError) as exc:
            last = exc
            if attempt >= retry:
                break
            time.sleep(min(8.0, 2.0 ** attempt))
    raise LLMError(str(last) if last else "LLM 调用失败")


def chat_json(
    provider: Provider,
    prompt: str,
    *,
    max_tokens: int = 1200,
    temperature: float = 0.2,
    retry: int = 3,
    timeout: float = 60.0,
) -> tuple[dict, dict]:
    text, usage = chat_text(
        provider,
        prompt,
        max_tokens=max_tokens,
        temperature=temperature,
        retry=retry,
        timeout=timeout,
    )
    try:
        data = _parse_json(text)
    except json.JSONDecodeError as exc:
        raise LLMError(f"LLM 返回不是合法 JSON：{text[:200]}") from exc
    if not isinstance(data, dict):
        raise LLMError(f"LLM 返回 JSON 不是对象：{str(data)[:200]}")
    return data, usage


def has_provider() -> bool:
    try:
        resolve_provider()
        return True
    except MissingKey:
        return False


def prompt_hash(*parts: str) -> str:
    import hashlib

    h = hashlib.sha1()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:16]


def compact_json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))
