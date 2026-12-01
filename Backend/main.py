import logging
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from Backend.models.post_request import PostRequest
from Backend.services.llm_service import LLMService, ConfigurationError
from Backend.services.prompt_service import PromptService

app = FastAPI(title="PostWave API", version="0.2.0")
logger = logging.getLogger(__name__)

class PostResponse(BaseModel):
    post: str

@app.get("/")
def home():
    return {"message": "Backend is running"}

@app.post("/generate-post", response_model=PostResponse)
def generate_post(data: PostRequest):
    prompt = PromptService.build_prompt(data.learning_text, data.style, data.audience)
    try:
        post = LLMService.generate_gemini(prompt)
    except ConfigurationError:
        raise HTTPException(503, "Generation is not configured. Ask the administrator to set GEMINI_API_KEY.")
    except Exception:
        logger.warning("Post generation failed")
        raise HTTPException(502, "The AI provider could not generate a post. Please try again.")
    return PostResponse(post=post)
