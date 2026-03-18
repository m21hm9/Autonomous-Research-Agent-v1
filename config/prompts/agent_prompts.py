from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from config.settings import settings


@dataclass(frozen=True)
class PromptBundle:
    name: str
    system_prompt: str


_CACHE: Dict[str, PromptBundle] | None = None


def _repo_root() -> Path:
    # This file is at config/prompts/agent_prompts.py
    return Path(__file__).resolve().parents[2]


def _load_single_md(path: Path) -> Dict[str, PromptBundle]:
    """
    Supports a combined markdown file with sections like:
    ## QUERY_UNDERSTANDING_AGENT
    <prompt...>
    """
    text = path.read_text(encoding="utf-8")
    # Split on headings. Keep heading name.
    parts = re.split(r"(?m)^\s*##\s+([A-Z0-9_]+)\s*$", text)
    bundles: Dict[str, PromptBundle] = {}
    if len(parts) < 3:
        # Treat as a single prompt bundle
        name = path.stem.upper()
        bundles[name] = PromptBundle(name=name, system_prompt=text.strip())
        return bundles

    # parts: [preamble, name1, body1, name2, body2, ...]
    for i in range(1, len(parts), 2):
        name = parts[i].strip().upper()
        body = (parts[i + 1] if i + 1 < len(parts) else "").strip()
        if not body:
            continue
        bundles[name] = PromptBundle(name=name, system_prompt=body)
    return bundles


def _load_root_agent_mds(root: Path) -> Dict[str, PromptBundle]:
    """
    Load all top-level .md files in the repo root as prompts.
    Your project stores one agent spec per markdown file, and some
    (e.g. MEMORY_COORDINATOR, SYSTEM_ORCHESTRATOR, CITATION_NETWORK_ANALYST)
    do not use the *_AGENT.md suffix, so we don't restrict by pattern here.
    """
    bundles: Dict[str, PromptBundle] = {}
    for md in root.glob("*.md"):
        name = md.stem.upper()
        text = md.read_text(encoding="utf-8").strip()
        if not text:
            continue
        bundles[name] = PromptBundle(name=name, system_prompt=text)
    return bundles


def load_all_prompts(force_reload: bool = False) -> Dict[str, PromptBundle]:
    global _CACHE
    if _CACHE is not None and not force_reload:
        return _CACHE

    root = _repo_root()
    bundles: Dict[str, PromptBundle] = {}

    if settings.prompts_md_path:
        md_path = Path(settings.prompts_md_path)
        if not md_path.is_absolute():
            md_path = (root / md_path).resolve()
        if md_path.exists():
            bundles.update(_load_single_md(md_path))

    # Always also load per-agent prompt files from root (your current layout).
    bundles.update(_load_root_agent_mds(root))

    # Normalize a few expected names (so code can use stable keys).
    aliases = {
        "SYSTEM_ORCHESTRATOR": "SYSTEM_ORCHESTRATOR",
        "SYSTEM_ORCHESTRATOR_AGENT": "SYSTEM_ORCHESTRATOR",
    }
    for k, v in aliases.items():
        if k in bundles and v not in bundles:
            bundles[v] = bundles[k]

    _CACHE = bundles
    return bundles


def get_agent_prompt(agent_key: str) -> str:
    prompts = load_all_prompts()
    key = agent_key.strip().upper()
    if key in prompts:
        return prompts[key].system_prompt
    # Try adding/removing _AGENT suffix
    if not key.endswith("_AGENT") and (key + "_AGENT") in prompts:
        return prompts[key + "_AGENT"].system_prompt
    if key.endswith("_AGENT") and key[:-6] in prompts:
        return prompts[key[:-6]].system_prompt
    available = ", ".join(sorted(prompts.keys()))
    raise KeyError(f"Prompt not found for '{agent_key}'. Available: {available}")

