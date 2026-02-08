"""
Prompt loader - Load prompt templates from src/prompts (service-local).
"""
import logging
from pathlib import Path
from typing import Optional

import yaml
from langchain_core.prompts import (
    ChatPromptTemplate,
    HumanMessagePromptTemplate,
    SystemMessagePromptTemplate,
)

logger = logging.getLogger(__name__)


class PromptLoader:
    """Load prompt templates from the service-local prompts directory."""

    def __init__(self, prompts_base_dir: Optional[Path] = None) -> None:
        if prompts_base_dir is not None:
            self.prompts_dir = Path(prompts_base_dir)
        else:
            # From src/utils/ go up to src/, then prompts/
            self.prompts_dir = Path(__file__).resolve().parent.parent / "prompts"
        if not self.prompts_dir.exists():
            raise FileNotFoundError(f"Prompts directory not found: {self.prompts_dir}")

    def load(self, category: str, name: str) -> ChatPromptTemplate:
        """
        Load a YAML prompt file and return a ChatPromptTemplate.

        Args:
            category: Subdirectory (e.g. 'agents').
            name: Filename without .yaml (e.g. 'react').

        Returns:
            ChatPromptTemplate built from system and/or human sections.

        Raises:
            FileNotFoundError: If the YAML file does not exist.
        """
        prompt_path = self.prompts_dir / category / f"{name}.yaml"
        if not prompt_path.exists():
            logger.error("Prompt not found: %s", prompt_path)
            raise FileNotFoundError(f"Prompt file not found: {prompt_path}")

        with open(prompt_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)

        if not config:
            raise ValueError(f"Empty or invalid YAML in {prompt_path}")

        messages = []
        if "system" in config:
            messages.append(
                SystemMessagePromptTemplate.from_template(config["system"])
            )
        if "human" in config:
            messages.append(
                HumanMessagePromptTemplate.from_template(config["human"])
            )

        if not messages:
            raise ValueError(
                f"YAML must contain at least 'system' or 'human': {prompt_path}"
            )

        return ChatPromptTemplate.from_messages(messages)


# Singleton for convenience
prompt_loader = PromptLoader()
