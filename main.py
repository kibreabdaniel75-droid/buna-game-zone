
import os
import httpx

from fastapi import FastAPI, Request, HTTPException

app = FastAPI(title="Buna Game Zone")

BOT_TOKEN = os.environ.get("BOT_TOKEN")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")

BINGO_URL = "https://buna-bingo-backend.kibreabdaniel75.workers.dev/"
KENO_URL = "https://keno-ndad.onrender.com"
HOME_URL = "https://kibreabdaniel75-droid.github.io/buna-game-zone/"

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"


async def telegram_request(method, data):
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            f"{TELEGRAM_API}/{method}",
            json=data
        )

        result = response.json()

        if not result.get("ok"):
            raise HTTPException(
                status_code=400,
                detail="Telegram API request failed"
            )

        return result


@app.get("/health")
async def health():
    return {"status": "Buna Game Zone online"}


@app.post("/webhook")
async def webhook(request: Request):

    if not BOT_TOKEN:
        raise HTTPException(500, "Bot token is missing")

    if WEBHOOK_SECRET:
        supplied_secret = request.headers.get(
            "X-Telegram-Bot-Api-Secret-Token", ""
        )

        if supplied_secret != WEBHOOK_SECRET:
            raise HTTPException(403, "Invalid webhook secret")

    update = await request.json()

    message = update.get("message", {})

    if not message:
        return {"ok": True}

    chat_id = message.get("chat", {}).get("id")
    text = message.get("text", "")

    if not chat_id:
        return {"ok": True}

    # MAIN MENU
    if text.startswith("/start") or text == "🏠 ዋና ማውጫ":

        # Persistent keyboard at the bottom
        reply_keyboard = {
            "keyboard": [
                [
                    {"text": "ℹ️ ስለ ጨዋታዎች"},
                    {"text": "📞 ድጋፍ"}
                ],
                [
                    {"text": "🏠 ዋና ማውጫ"}
                ]
            ],
            "resize_keyboard": True,
            "is_persistent": True
        }

        await telegram_request("sendMessage", {
            "chat_id": chat_id,
            "text": (
                "☕ እንኳን ወደ ቡና ጌም ዞን "
                "በደህና መጡ! 🎮\n\n"
                "የሚፈልጉትን ጨዋታ ይምረጡ።\n\n"
                "🎱 ቡና ቢንጎ\n"
                "🎯 ቡና ኬኖ\n\n"
                "መልካም ዕድል! 🍀"
            ),
            "reply_markup": reply_keyboard
        })

        # Inline game buttons inside the chat
        inline_keyboard = {
            "inline_keyboard": [
                [
                    {
                        "text": "🚀 Open App / አፕ ክፈት",
                        "web_app": {"url": HOME_URL}
                    }
                ],
                [
                    {
                        "text": "🎱 BUNA BINGO",
                        "web_app": {"url": BINGO_URL}
                    },
                    {
                        "text": "🎯 BUNA KENO",
                        "web_app": {"url": KENO_URL}
                    }
                ]
            ]
        }

        await telegram_request("sendMessage", {
            "chat_id": chat_id,
            "text": "🎮 CHOOSE YOUR GAME",
            "reply_markup": inline_keyboard
        })

    # ABOUT GAMES
    elif text == "ℹ️ ስለ ጨዋታዎች":

        await telegram_request("sendMessage", {
            "chat_id": chat_id,
            "text": (
                "☕ ቡና ጌም ዞን\n\n"
                "🎱 ቡና ቢንጎ\n"
                "🎯 ቡና ኪኖ\n\n"
                "ከምናሌው የሚፈልጉትን "
                "ጨዋታ ይምረጡ።"
            )
        })

    # SUPPORT
    elif text == "📞 ድጋፍ":

        await telegram_request("sendMessage", {
            "chat_id": chat_id,
            "text": "ለእገዛ @bunabingoosupport ያነጋግሩ።"
        })

    return {"ok": True}
