"""Configuration management for the React MCP Agent."""
import os
from pydantic import BaseModel, Field


class Configuration(BaseModel):
    mcp_config_path: str = Field(default="mcp.json")
    model_name: str = Field(default_factory=lambda: os.getenv("MODEL_NAME", "gpt-4o"))
    temperature: int = Field(default=0)
    streaming: bool = Field(default=False)
