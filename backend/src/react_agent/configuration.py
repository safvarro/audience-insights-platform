"""Define minimal configurable parameters for the agent."""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from typing import Annotated, Optional

from langchain_core.runnables import RunnableConfig, ensure_config

from src.react_agent import prompts


@dataclass(kw_only=True)
class Configuration:
    """Minimal configuration for the agent."""

    system_prompt: str = field(
        default=prompts.SYSTEM_PROMPT,
        metadata={
            "description": "The system prompt to use for the agent's interactions."
        },
    )

    model: Annotated[str, {"__template_metadata__": {"kind": "llm"}}] = field(
        default=os.getenv("MODEL", "openai/gpt-5.4"),
        metadata={
            "description": "The language model for the agent. Format: provider/model."
        },
    )

    greeting_prompt: str = field(
        default=prompts.GREETING_PROMPT,
        metadata={
            "description": "Prompt used by the greeting node when the user opens the chat with an empty message."
        },
    )

    greeting_model: Annotated[str, {"__template_metadata__": {"kind": "llm"}}] = field(
        default=os.getenv("GREETING_MODEL", "openai/gpt-4.1-mini"),
        metadata={
            "description": "The language model for the greeting node. Format: provider/model."
        },
    )

    data_source: str = field(
        metadata={
            "description": "The data source to query (e.g., 'zoom-info', 'indy-11'). Must be provided by the API layer."
        },
    )

    @classmethod
    def from_runnable_config(
        cls, config: Optional[RunnableConfig] = None
    ) -> "Configuration":
        """Create a Configuration instance from a RunnableConfig object."""
        config = ensure_config(config)
        configurable = config.get("configurable") or {}
        _fields = {f.name for f in fields(cls) if f.init}
        return cls(**{k: v for k, v in configurable.items() if k in _fields})
