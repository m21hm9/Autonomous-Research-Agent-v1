from __future__ import annotations

from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI

from config.settings import settings


def deepseek_enabled() -> bool:
    return bool(settings.deepseek_api_key)


def _client() -> AsyncOpenAI:
    if not settings.deepseek_api_key:
        raise RuntimeError("DEEPSEEK_API_KEY not set")
    return AsyncOpenAI(api_key=settings.deepseek_api_key, base_url=settings.deepseek_base_url)


async def deepseek_chat_json(system_prompt: str, user_payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ask DeepSeek to return STRICT JSON (no prose).
    """
    client = _client()
    messages = [
        {"role": "system", "content": system_prompt.strip()},
        {
            "role": "user",
            "content": (
                "Return ONLY valid JSON for the specified OUTPUT FORMAT. "
                "No markdown, no backticks, no extra keys.\n\n"
                f"INPUT:\n{user_payload}"
            ),
        },
    ]
    resp = await client.chat.completions.create(model=settings.deepseek_chat_model, messages=messages, temperature=0.2)
    content = resp.choices[0].message.content or ""
    from utils.json_utils import extract_json_object

    data = extract_json_object(content)
    if not isinstance(data, dict):
        raise ValueError("DeepSeek response was not a JSON object")
    return data


async def deepseek_embed(text: str) -> list[float]:
    """
    DeepSeek embeddings via OpenAI-compatible API.
    Model name is controlled by DEEPSEEK_EMBEDDING_MODEL.
    """
    client = _client()
    resp = await client.embeddings.create(model=settings.deepseek_embedding_model, input=text)
    return resp.data[0].embedding

