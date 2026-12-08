# brain.py - Kale's AI brain. The only file that knows about Gemini.
from dotenv import load_dotenv
from google import genai
from google.genai import types

from tools import get_time, open_app, open_website

load_dotenv()
client = genai.Client()

MODEL = "gemini-3.1-flash-lite"

PERSONALITY = (
    "You are Kale, a voice assistant that lives on the user's laptop. "
    "Keep replies short: one or two sentences. "
    "Use your tools when they help. Never say you did something you didn't."
)

chat = client.chats.create(
    model=MODEL,
    config=types.GenerateContentConfig(
        system_instruction=PERSONALITY,
        tools=[get_time, open_app, open_website],
    ),
)


def think(message: str) -> str:
    """Sends a message to the AI and returns Kale's answer."""
    response = chat.send_message(message)
    return response.text or "Done."
