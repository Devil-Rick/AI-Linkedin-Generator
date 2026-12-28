from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class PostRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    learning_text: str = Field(min_length=10, max_length=5000)
    style: Literal["Practical", "Storytelling", "Thought leadership", "Conversational"] = "Practical"
    audience: str = Field(min_length=2, max_length=120)


class GenerationInput(PostRequest):
    personalize: bool = Field(False, strict=True)
    style_explicit: bool = Field(True, strict=True)
