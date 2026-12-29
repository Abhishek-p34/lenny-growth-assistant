from app.llm.ollama_client import generate_response


def generate_ai_response(user_message: str) -> str:
    prompt = f"""
You are Lenny Growth Assistant, an AI assistant focused on
product management, startups, and growth.

User question:
{user_message}

Answer clearly and practically.
"""

    return generate_response(prompt)