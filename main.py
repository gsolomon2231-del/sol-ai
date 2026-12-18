import os
import asyncio
import logging

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message
from google import genai

Load private environment settings

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OWNER_TELEGRAM_ID = os.getenv("OWNER_TELEGRAM_ID")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sol-ai")

router = Router()

Temporary conversation memory.

Persistent database memory will be added in a later phase.

conversation_history = {}

SYSTEM_INSTRUCTION = """
You are SOL AI, a personal executive assistant.

Your owner is Solomon.

Your responsibilities:

- Answer questions clearly and intelligently.
- Help organize tasks and projects.
- Assist with research and planning.
- Draft professional communications.
- Be honest about your capabilities.
- Never claim to have completed an action you did not perform.

You have limited autonomy.
You must obtain explicit owner approval before sensitive external actions.
Never request passwords, login codes, or API secrets.
You cannot independently spend money, send external messages,
or delete important files.
"""

def is_owner(message: Message) -> bool:
if not OWNER_TELEGRAM_ID:
return False

return (
    message.from_user is not None
    and str(message.from_user.id) == OWNER_TELEGRAM_ID
    and message.chat.type == "private"
)

@router.message(Command("id"))
async def show_telegram_id(message: Message):
if message.from_user is None:
return

await message.answer(
    f"Your Telegram user ID is:\n{message.from_user.id}\n\n"
    "Keep this number private and configure it as "
    "OWNER_TELEGRAM_ID in your secure environment settings."
)

@router.message(CommandStart())
async def start_handler(message: Message):
if not is_owner(message):
await message.answer(
"SOL AI is being configured. "
"Access is restricted to its authorized owner."
)
return

await message.answer(
    "Hello Solomon! 👋\n\n"
    "SOL AI is online.\n"
    "Your personal AI assistant is ready.\n\n"
    "Send me a message to get started."
)

@router.message(Command("reset"))
async def reset_handler(message: Message):
if not is_owner(message):
return

conversation_history.pop(message.chat.id, None)
await message.answer("Your temporary conversation context has been reset.")

@router.message()
async def chat_handler(message: Message):
if not is_owner(message):
return

if not message.text:
    await message.answer(
        "For now, I can process text messages. "
        "Image, document and voice support will be added later."
    )
    return

if not GEMINI_API_KEY:
    await message.answer("SOL AI is not configured yet. Please contact its administrator.")
    return

status = await message.answer("SOL AI is thinking... 🧠")

try:
    client = genai.Client(api_key=GEMINI_API_KEY)

    history = conversation_history.setdefault(message.chat.id, [])
    history.append({"role": "user", "parts": [message.text]})

    # Keep a limited amount of temporary conversation context.
    history[:] = history[-12:]

    contents = [
        {"role": "user", "parts": [{"text": SYSTEM_INSTRUCTION}]},
    ]

    for item in history:
        contents.append({
            "role": item["role"],
            "parts": [{"text": item["parts"][0]}]
        })

    response = await client.aio.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
    )

    answer = response.text or "I couldn't generate a text response. Please try again."

    history.append({"role": "model", "parts": [answer]})
    history[:] = history[-12:]

    # Telegram messages have a length limit.
    for start in range(0, len(answer), 4000):
        await message.answer(answer[start:start + 4000])

    await status.delete()

except Exception:
    logger.exception("SOL AI message processing failed")
    await status.edit_text(
        "I encountered a temporary technical problem. "
        "Please try again shortly."
    )

async def main():
if not TELEGRAM_BOT_TOKEN:
raise RuntimeError("TELEGRAM_BOT_TOKEN is missing.")

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing.")

if not OWNER_TELEGRAM_ID:
    raise RuntimeError(
        "OWNER_TELEGRAM_ID is missing. "
        "Use /id to discover your Telegram ID first."
    )

bot = Bot(token=TELEGRAM_BOT_TOKEN)
dispatcher = Dispatcher()
dispatcher.include_router(router)

logger.info("Starting SOL AI Telegram bot")

try:
    await dispatcher.start_polling(bot)
finally:
    await bot.session.close()

if name == "main":
asyncio.run(main())
