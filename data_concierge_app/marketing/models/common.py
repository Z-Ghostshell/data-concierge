"""Shared marketing strategy and output metadata models."""

from pydantic import BaseModel, Field


class StrategyMetadata(BaseModel):
    name: str = Field(..., description="Strategy name")
    description: str = Field(default="", description="Strategy description")
    version: str = Field(default="1.0", description="Strategy version")
    created_at: str | None = Field(default=None, description="ISO timestamp when created")
    type: str = Field(..., description="Strategy type identifier")
    source_strategy: str | None = Field(default=None, description="Source strategy that produced this output")


class AIConfig(BaseModel):
    model_id: str = Field("gpt-5.4", description="LLM model ID")
    temperature: float = Field(0.7, description="Temperature for text generation")
    max_output_tokens: int = Field(1024, description="Maximum tokens in AI response")
    max_prompt_tokens: int = Field(100_000, description="Token budget for prompt content")
    top_p: float = Field(0.9, description="Top-p sampling parameter")
    top_k: int = Field(40, description="Top-k sampling parameter")


class BaseStrategy(BaseModel):
    metadata: StrategyMetadata
    ai: AIConfig = Field(default_factory=AIConfig)
