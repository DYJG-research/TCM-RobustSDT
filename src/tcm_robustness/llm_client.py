"""Async OpenAI-compatible chat client.

One AsyncChatClient per endpoint owns:
  - an httpx.AsyncClient (HTTP/2, keep-alive),
  - an asyncio.Semaphore that bounds in-flight requests,
  - a tenacity retry policy with exponential backoff.

The client builds the request body according to the endpoint's
`disable_thinking_strategy`, leaves response normalization to the caller
(see extractors.normalize_response), and never logs base_url, api_key, or
model_name. Logs only mention `role=...` and request shape.
"""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, AsyncIterator

import httpx
from tenacity import (
    AsyncRetrying,
    RetryError,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .config import EndpointConfig, JudgeConfig
from .extractors.response_normalizer import ResponseStyle, normalize_response

logger = logging.getLogger(__name__)


@dataclass
class ChatResult:
    """Outcome of a chat call."""

    text: str  # normalized final answer
    raw: dict[str, Any]  # raw JSON response from the server
    latency_s: float
    attempts: int


class _RetriableError(Exception):
    """Wrap transient HTTP / network errors so tenacity can retry them."""


def _apply_disable_thinking(
    body: dict[str, Any], strategy: str
) -> dict[str, Any]:
    """Inject parameters that disable / minimize chain-of-thought.

    The OpenAI Python SDK's `extra_body=` kwarg is a client-side convention:
    the SDK flattens its keys into the top-level request body before sending.
    Since we POST raw JSON via httpx, we must mirror that behavior — vendor
    examples like `extra_body={"enable_thinking": False}` translate to
    `body["enable_thinking"] = False` on the wire, not a nested `extra_body`
    field (which DashScope / Zhipu / DeepSeek silently ignore).
    """
    if strategy == "none":
        return body
    if strategy == "extra_body_enable_thinking":
        body["enable_thinking"] = False
    elif strategy == "extra_body_chat_template":
        body["chat_template_kwargs"] = {"enable_thinking": False}
    elif strategy == "reasoning_effort_minimal":
        body["reasoning_effort"] = "minimal"
    else:
        raise ValueError(f"Unknown disable_thinking_strategy: {strategy!r}")
    return body


def _build_body(
    *,
    model_name: str,
    messages: list[dict[str, str]],
    temperature: float,
    top_p: float,
    max_tokens: int,
    disable_thinking_strategy: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
    }
    if extra:
        body.update(extra)
    return _apply_disable_thinking(body, disable_thinking_strategy)


class AsyncChatClient:
    """Single-endpoint async chat client with concurrency cap and retry."""

    def __init__(
        self,
        *,
        role: str,
        base_url: str,
        api_key: str,
        model_name: str,
        max_concurrency: int,
        timeout_s: float,
        retry_max: int,
        retry_backoff: float,
        temperature: float,
        top_p: float,
        max_tokens: int,
        disable_thinking_strategy: str,
        response_style: ResponseStyle,
    ) -> None:
        self._role = role
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model_name = model_name
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._timeout_s = timeout_s
        self._retry_max = retry_max
        self._retry_backoff = retry_backoff
        self._temperature = temperature
        self._top_p = top_p
        self._max_tokens = max_tokens
        self._disable_thinking_strategy = disable_thinking_strategy
        self._response_style: ResponseStyle = response_style

        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_s),
            limits=httpx.Limits(
                max_connections=max_concurrency * 2,
                max_keepalive_connections=max_concurrency,
            ),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            http2=False,
        )

    @classmethod
    def from_endpoint(
        cls, ep: EndpointConfig, *, role: str = "model"
    ) -> "AsyncChatClient":
        return cls(
            role=role,
            base_url=ep.base_url,
            api_key=ep.api_key or "EMPTY",
            model_name=ep.model_name,
            max_concurrency=ep.max_concurrency,
            timeout_s=ep.timeout_s,
            retry_max=ep.retry_max,
            retry_backoff=ep.retry_backoff,
            temperature=ep.temperature,
            top_p=ep.top_p,
            max_tokens=ep.max_tokens,
            disable_thinking_strategy=ep.disable_thinking_strategy,
            response_style=ep.response_style,
        )

    @classmethod
    def from_judge(cls, jc: JudgeConfig, *, role: str) -> "AsyncChatClient":
        return cls(
            role=role,
            base_url=jc.base_url,
            api_key=jc.api_key or "EMPTY",
            model_name=jc.model_name,
            max_concurrency=jc.max_concurrency,
            timeout_s=jc.timeout_s,
            retry_max=jc.retry_max,
            retry_backoff=jc.retry_backoff,
            temperature=jc.temperature,
            top_p=1.0,
            max_tokens=jc.max_tokens,
            # The LLM judge is a vLLM-served Qwen3 model. vLLM's native lever
            # for turning off thinking is chat_template_kwargs.enable_thinking;
            # the root-level `enable_thinking` is a DashScope-aggregator
            # convention vLLM ignores, so using the wrong strategy lets
            # reasoning eat the whole max_tokens budget and leaves content="".
            disable_thinking_strategy=(
                "extra_body_chat_template" if not jc.enable_thinking else "none"
            ),
            response_style="plain",
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "AsyncChatClient":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        extra_body: dict[str, Any] | None = None,
    ) -> ChatResult:
        """Issue a chat completion call; return normalized text + raw response."""
        body = _build_body(
            model_name=self._model_name,
            messages=messages,
            temperature=self._temperature,
            top_p=self._top_p,
            max_tokens=self._max_tokens,
            disable_thinking_strategy=self._disable_thinking_strategy,
            extra=extra_body,
        )
        url = f"{self._base_url}/chat/completions"

        attempts_seen = 0
        retryer = AsyncRetrying(
            reraise=True,
            stop=stop_after_attempt(max(1, self._retry_max)),
            wait=wait_exponential(
                multiplier=self._retry_backoff, min=self._retry_backoff, max=30
            ),
            retry=retry_if_exception_type(_RetriableError),
        )

        start = time.perf_counter()
        async with self._semaphore:
            try:
                async for attempt in retryer:
                    with attempt:
                        attempts_seen = attempt.retry_state.attempt_number
                        try:
                            resp = await self._client.post(url, json=body)
                        except (
                            httpx.TransportError,
                            httpx.ReadTimeout,
                            httpx.ConnectTimeout,
                            httpx.RemoteProtocolError,
                        ) as e:
                            raise _RetriableError(str(e)) from e
                        if resp.status_code in (408, 425, 429, 500, 502, 503, 504):
                            raise _RetriableError(
                                f"http {resp.status_code} on role={self._role}"
                            )
                        if resp.status_code >= 400:
                            # Non-retriable: raise once, do not retry.
                            text_snippet = resp.text[:500]
                            raise httpx.HTTPStatusError(
                                f"role={self._role} status={resp.status_code} body={text_snippet}",
                                request=resp.request,
                                response=resp,
                            )
                        raw = resp.json()
            except RetryError as e:
                raise _RetriableError(str(e)) from e

        latency = time.perf_counter() - start
        text = normalize_response(raw, self._response_style)
        logger.debug(
            "chat ok role=%s attempts=%d latency_s=%.3f tokens<=%d",
            self._role,
            attempts_seen,
            latency,
            self._max_tokens,
        )
        return ChatResult(text=text, raw=raw, latency_s=latency, attempts=attempts_seen)


@asynccontextmanager
async def open_clients(
    clients: dict[str, AsyncChatClient],
) -> AsyncIterator[dict[str, AsyncChatClient]]:
    """Context manager that closes every client on exit."""
    try:
        yield clients
    finally:
        await asyncio.gather(
            *(c.aclose() for c in clients.values()), return_exceptions=True
        )
