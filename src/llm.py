"""OpenAI-compatible async LLM client with token tracking."""

from __future__ import annotations

import json
import aiohttp
from dataclasses import dataclass, field

from .config import get_config


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def add(self, other: "TokenUsage") -> None:
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens
        self.total_tokens += other.total_tokens

    def to_dict(self) -> dict:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass
class LLMResponse:
    content: str
    usage: TokenUsage = field(default_factory=TokenUsage)
    model: str = ""
    raw: dict = field(default_factory=dict)


class LLMClient:
    """Async client for OpenAI-compatible chat completion APIs."""

    def __init__(self, config: dict | None = None):
        self.config = config or get_config()
        llm = self.config.get("llm", {})
        self.api_key: str = llm.get("api_key", "")
        self.base_url: str = llm.get("base_url", "https://api.openai.com/v1").rstrip("/")
        self.model: str = llm.get("model", "gpt-4o")
        self.max_tokens: int = int(llm.get("max_tokens", 4096))
        self.temperature: float = float(llm.get("temperature", 0.3))
        self.timeout: int = int(llm.get("timeout", 120))
        self._session: aiohttp.ClientSession | None = None
        self.total_usage = TokenUsage()

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            self._session = aiohttp.ClientSession(
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=self.timeout),
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def chat(
        self,
        messages: list[dict],
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Send a chat completion request.

        Args:
            messages: List of {"role": ..., "content": ...} dicts.
            system: Optional system prompt (prepended).
            temperature: Override default temperature.
            max_tokens: Override default max_tokens.
            json_mode: Request JSON response format.

        Returns:
            LLMResponse with content and token usage.
        """
        session = await self._get_session()

        full_messages = []
        if system:
            full_messages.append({"role": "system", "content": system})
        full_messages.extend(messages)

        payload: dict = {
            "model": self.model,
            "messages": full_messages,
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": max_tokens if max_tokens is not None else self.max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        url = f"{self.base_url}/chat/completions"
        async with session.post(url, json=payload) as resp:
            if resp.status != 200:
                error_body = await resp.text()
                raise RuntimeError(f"LLM API error {resp.status}: {error_body}")
            data = await resp.json()

        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        usage_raw = data.get("usage", {})
        usage = TokenUsage(
            prompt_tokens=usage_raw.get("prompt_tokens", 0),
            completion_tokens=usage_raw.get("completion_tokens", 0),
            total_tokens=usage_raw.get("total_tokens", 0),
        )
        self.total_usage.add(usage)

        return LLMResponse(
            content=content,
            usage=usage,
            model=data.get("model", self.model),
            raw=data,
        )

    async def chat_json(
        self,
        messages: list[dict],
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> dict:
        """Send a chat request expecting JSON output, parsed into a dict."""
        resp = await self.chat(messages, system=system, temperature=temperature,
                               max_tokens=max_tokens, json_mode=True)
        try:
            return json.loads(resp.content)
        except json.JSONDecodeError:
            # Return raw content wrapped in a dict if parsing fails
            return {"raw_response": resp.content}
