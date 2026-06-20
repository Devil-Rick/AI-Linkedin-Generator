import os
from dotenv import load_dotenv
from google import genai
from groq import Groq


load_dotenv()

class LLMService:
    
    def __init__(self):
        self.gemini_client = genai.Client(api_key=os.getenv('Gemini_API_Key'))
        self.groq_client = Groq( api_key = os.getenv('GROQ_API_KEY'))
    
    
    @staticmethod
    def _generate_gemini(self, prompt: str) -> str:
        
        response = self.gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        
        return response.text
    
    # upgrading to groq output
    def _generate_groq(self, prompt: str) -> str:
        
        response = self.groq_client.chat.completions.create(
            model = "llama-3.3-70b-versatile",
            message = [
                {
                    "role": "system",
                    "content": "You are an expert LinkedIn content strategist."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )
        
        return response.choices[0].message.content
    
    
    # Will be adding another LLM service later tp upgrade
        
        
    
    
    