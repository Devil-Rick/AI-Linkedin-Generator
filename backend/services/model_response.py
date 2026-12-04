"""Conservative final-answer extraction; never serialize provider metadata."""
import re

from langchain_core.messages import AIMessage, AIMessageChunk

from backend.core.exceptions import MalformedProviderResponse

INLINE_REASONING = re.compile(r"<\s*/?\s*(?:think|thinking|analysis)\s*>|(?:<\|channel\|>|\[channel\])analysis", re.I)


def final_text(response: AIMessage, provider: str) -> str:
    """Require complete non-tool output, then extract supported text in order.

    Character/whitespace validation stays in LLMService._text, inside the same
    owned-client context. Thinking blocks are ignored; other nontext output fails.
    """
    if not isinstance(response, AIMessage) or isinstance(response, AIMessageChunk):
        raise MalformedProviderResponse("Provider returned an unsupported message")
    expected = {"gemini": "STOP", "groq": "stop"}[provider]
    if response.response_metadata.get("finish_reason") != expected:
        raise MalformedProviderResponse("Provider did not complete the draft")
    if (response.tool_calls or response.invalid_tool_calls
            or any(response.additional_kwargs.get(key)
                   for key in ("tool_calls", "function_call", "executed_tools"))):
        raise MalformedProviderResponse("Provider returned tool output")

    content = response.content
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") in {"thinking", "reasoning"}:
                continue
            elif isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                if not block.get("thought"):
                    parts.append(block["text"])
            else:
                raise MalformedProviderResponse("Provider returned unsupported content")
        text = "".join(parts)
    else:
        raise MalformedProviderResponse("Provider returned unsupported content")
    # Do not attempt to repair or display an inline reasoning transcript.
    if INLINE_REASONING.search(text):
        raise MalformedProviderResponse("Provider returned inline reasoning")
    return text


def google_token_counts(usage) -> dict[str, int]:
    """Keep reported Google counts before the adapter normalizes missing values."""
    if usage is None:
        return {}
    values = {"input_tokens": usage.prompt_token_count,
              "output_tokens": usage.candidates_token_count,
              "total_tokens": usage.total_token_count}
    counts = {key: value for key, value in values.items() if type(value) is int and value >= 0}
    thoughts = usage.thoughts_token_count
    if "output_tokens" in counts and type(thoughts) is int and thoughts >= 0:
        counts["output_tokens"] += thoughts
    return counts


def token_counts(response: AIMessage, provider: str) -> dict[str, int]:
    """Allowlist counts only; do not log raw usage/response metadata.

    Groq retains raw usage in response_metadata. The Google boundary preserves
    available numeric counts before adapter defaults. Never synthesize totals.
    """
    if not isinstance(response, AIMessage):
        return {}
    if provider == "groq":
        usage = response.response_metadata.get("token_usage") or {}
        names = {"input_tokens": "prompt_tokens", "output_tokens": "completion_tokens", "total_tokens": "total_tokens"}
    else:
        usage = response.response_metadata.get("postwave_token_counts") or {}
        names = {name: name for name in ("input_tokens", "output_tokens", "total_tokens")}
    if not isinstance(usage, dict):
        return {}
    return {name: usage[key] for name, key in names.items()
            if type(usage.get(key)) is int and usage[key] >= 0}
