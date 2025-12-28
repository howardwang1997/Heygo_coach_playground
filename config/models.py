"""LLM Model Configuration Loader

Loads model configurations from .env file.
Supports multiple models with pattern: MODEL_N_NAME, MODEL_N_BASE_URL, MODEL_N_API_KEY
"""

import os
import re
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv
from openai import OpenAI


@dataclass
class ModelConfig:
    """Configuration for a single LLM model."""
    name: str
    base_url: str
    api_key: str

    def __str__(self) -> str:
        return self.name


def load_model_configs() -> dict[str, ModelConfig]:
    """Load all model configurations from environment variables.

    Returns:
        Dictionary mapping model name to ModelConfig
    """
    load_dotenv()

    configs: dict[str, ModelConfig] = {}

    # Find all MODEL_N_NAME patterns
    pattern = re.compile(r"MODEL_(\d+)_NAME")

    for key, value in os.environ.items():
        match = pattern.match(key)
        if match:
            model_num = match.group(1)
            name = value
            base_url = os.getenv(f"MODEL_{model_num}_BASE_URL", "")
            api_key = os.getenv(f"MODEL_{model_num}_API_KEY", "")

            if name and base_url and api_key:
                configs[name] = ModelConfig(
                    name=name,
                    base_url=base_url,
                    api_key=api_key
                )

    return configs


def get_llm_client(config: ModelConfig) -> OpenAI:
    """Create an OpenAI-compatible client for the given model config.

    Args:
        config: ModelConfig with base_url and api_key

    Returns:
        OpenAI client configured for the model
    """
    return OpenAI(
        base_url=config.base_url,
        api_key=config.api_key
    )


def call_llm(
    config: ModelConfig,
    system_message: str,
    human_message: str,
    temperature: float = 0.7,
    max_tokens: int = 2000
) -> tuple[str, dict]:
    """Call an LLM with the given messages.

    Args:
        config: Model configuration
        system_message: System prompt
        human_message: User message
        temperature: Sampling temperature
        max_tokens: Maximum tokens in response

    Returns:
        Tuple of (response_text, usage_info)
    """
    client = get_llm_client(config)

    messages = []
    if system_message:
        messages.append({"role": "system", "content": system_message})
    messages.append({"role": "user", "content": human_message})

    response = client.chat.completions.create(
        model=config.name,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens
    )

    usage_info = {
        "model": config.name,
        "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
        "completion_tokens": response.usage.completion_tokens if response.usage else 0,
        "total_tokens": response.usage.total_tokens if response.usage else 0
    }

    return response.choices[0].message.content or "", usage_info
