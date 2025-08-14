import openai
import os
from dotenv import load_dotenv

load_dotenv()
openai.api_key = os.getenv("OPEN_AI_KEY")

def get_intent(message: str) -> str:
    try:
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",  # or gpt-4 if enabled
            messages=[
                {"role": "system", "content": "You are an intent classification assistant. Given a message, return one of the following intents: greeting, farewell, help, or unknown."},
                {"role": "user", "content": f"Classify the intent of this message: '{message}'"}
            ],
            temperature=0
        )

        intent = response.choices[0].message["content"].strip().lower()
        return intent if intent in ["greeting", "farewell", "help", "unknown"] else "unknown"

    except Exception as e:
        print("OpenAI Error:", e)
        return "unknown"

