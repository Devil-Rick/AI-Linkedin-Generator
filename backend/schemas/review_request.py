from pydantic import Field
from backend.schemas.post_request import PostRequest


class ReviewRequest(PostRequest):
    post: str = Field(min_length=1, max_length=12000)
