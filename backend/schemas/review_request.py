from pydantic import Field
from backend.schemas.post_request import PostRequest
from backend.schemas.knowledge import KnowledgeApplication


class ReviewRequest(PostRequest):
    knowledge: KnowledgeApplication | None = None
    post: str = Field(min_length=1, max_length=12000)
