import openai
import os
from dotenv import load_dotenv

load_dotenv()

# Use the environment variable from router file or get it here again
openai.api_key = os.getenv("OPEN_AI_KEY")

def get_response(intent: str, user_msg: str) -> str:
    if intent == "some_intent":
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": user_msg}]
        )
        return response.choices[0].message["content"]
    else:
        return "Sorry, I didn’t understand that."
