from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from config.prompts import get_agent_prompt


@dataclass
class AgentResult:
    ok: bool
    data: Dict[str, Any]


class BaseAgent:
    """
    Deterministic agent wrapper.

    This project is "agentic" in architecture, but each agent can be implemented
    with either:
    - pure Python logic (default here), or
    - an LLM call (you can plug in later).
    """

    agent_key: str

    def __init__(self, agent_key: str):
        self.agent_key = agent_key
        self.prompt = get_agent_prompt(agent_key)

    async def run(self, payload: Dict[str, Any]) -> AgentResult:  # pragma: no cover
        raise NotImplementedError

