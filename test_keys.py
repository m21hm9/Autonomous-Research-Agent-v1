from __future__ import annotations

import asyncio
from pprint import pprint

from config.settings import settings
from database.supabase_client import get_supabase
from utils.deepseek_client import deepseek_enabled, deepseek_chat_json
from utils.tavily_client import tavily_enabled, tavily_search


async def test_deepseek() -> None:
    print("=== DeepSeek test ===")
    if not deepseek_enabled():
        print("DEEPSEEK_API_KEY not set; skipping.")
        return

    try:
        payload = {
            "user_query": "test query about transformers",
            "session_context": {},
            "user_profile": {"expertise_level": "intermediate", "research_interests": {}},
            "interaction_history": [],
        }
        data = await deepseek_chat_json(
            "You are a minimal test agent. OUTPUT FORMAT: {\"ok\": true, \"echo\": \"string\"}.",
            payload,
        )
        print("DeepSeek response:")
        pprint(data)
    except Exception as e:
        print("DeepSeek error:", repr(e))


def test_tavily() -> None:
    print("\n=== Tavily test ===")
    if not tavily_enabled():
        print("TAVILY_API_KEY not set; skipping.")
        return

    try:
        results = tavily_search("site:arxiv.org attention is all you need", max_results=3)
        print(f"Got {len(results)} Tavily results")
        for r in results:
            print("-", r.title, "->", r.url)
    except Exception as e:
        print("Tavily error:", repr(e))


def test_supabase() -> None:
    print("\n=== Supabase test ===")
    if not settings.supabase_url or not settings.supabase_service_role_key:
        print("Supabase URL or service role key not set; skipping.")
        return

    try:
        sb = get_supabase()
        res = sb.table("users").select("id").limit(1).execute()
        print("Supabase users query OK, rows:", len(res.data or []))
    except Exception as e:
        print("Supabase error:", repr(e))


async def main() -> None:
    await test_deepseek()
    test_tavily()
    test_supabase()


if __name__ == "__main__":
    asyncio.run(main())

