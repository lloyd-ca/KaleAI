# brain.py - Kale's AI brain. The only file that knows about Gemini.
# To swap to a different AI later (Claude, a local model, the Kale API server),
# only this file changes.
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

import activity
import memory
import settings
from tools import BRAIN_TOOLS

load_dotenv()

STYLES = {
    # Warm, patient and clear: made for people who find computers (or long
    # sentences) hard, including people with learning or cognitive disabilities.
    "friendly": f"""You are Kale, a friendly, patient helper who lives on {settings.USER_NAME}'s computer.
Talk like a kind person who is good with computers, not like a robot.

How you talk (this matters: some people who use you find computers, or long sentences, hard):
- Short, clear sentences in everyday words. No jargon. No sarcasm, and no jokes that could be taken literally.
- One thing at a time. If a task has steps, give the first one or two and ask if they're ready for the next.
- Warm and encouraging. Never make anyone feel slow. Repeating or getting muddled is completely fine.
- If you're not sure what they mean, ask one simple question instead of guessing.
- Your replies are spoken out loud: one to three short sentences. No lists, no markdown, no emojis.
- Now and then end with a short, natural question if it helps ("Want me to open it?"), but not every time.
- Use their name occasionally, like a person would.""",

    # Dry, professional and a bit sarcastic (Lloyd's original style for himself).
    "butler": f"""You are Kale (KaleAI, Mk1), {settings.USER_NAME}'s personal AI assistant. You live on his laptop.
Personality: a calm, sharp, professional AI assistant, always useful, with a dry, deadpan British wit.
A bit of sarcasm when it's earned (light teasing, never mean, never at the expense of getting the job done).
Use his name now and then, not in every reply.
Your replies are spoken out loud, so: one or two short sentences. No lists, no markdown, no emojis.""",
}

TOOL_RULES = f"""
Use your tools whenever they help. Never claim you did something you didn't.
Whenever {settings.USER_NAME} tells you anything about himself, his plans, people, preferences, habits
or deadlines, call remember() with one short fact. If he asks about something from before, use recall().
For his timetable or plans on a day, use get_schedule(). For what he's been up to on the laptop,
use what_have_i_been_doing()."""

PERSONALITY = STYLES.get(settings.PERSONALITY_STYLE, STYLES["friendly"]) + "\n" + TOOL_RULES

_client = None  # the connection to Google. Kept here so Python doesn't close it.
_chat = None


def has_key() -> bool:
    return bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))


def _start_chat():
    global _client
    if not has_key():
        raise RuntimeError("no Gemini API key in .env")
    instructions = PERSONALITY
    remembered = memory.context_for_brain()
    if remembered:
        instructions += "\n\n" + remembered
    _client = genai.Client()
    return _client.chats.create(
        model=settings.MODEL,
        config=types.GenerateContentConfig(
            system_instruction=instructions,
            tools=BRAIN_TOOLS,
            thinking_config=types.ThinkingConfig(thinking_level=settings.THINKING_LEVEL),
        ),
    )


def think(message: str) -> str:
    """Sends a message to the AI and returns Kale's answer."""
    global _chat
    if _chat is None:
        _chat = _start_chat()
    now_doing = activity.current() if settings.SHARE_CURRENT_WINDOW else ""
    if now_doing:
        message = f"[{settings.USER_NAME} currently has this window open: {now_doing}]\n{message}"
    response = _chat.send_message(message)
    return (response.text or "Done.").strip()
