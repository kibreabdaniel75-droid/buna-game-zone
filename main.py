
import os
import httpx

from fastapi import FastAPI, Request, HTTPException

app = FastAPI(title="Buna Game Zone")

BOT_TOKEN = os.environ.get("BOT_TOKEN")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")

BINGO_URL = "https://buna-bingo-backend.kibreabdaniel75.workers.dev/"
KENO_URL = "https://keno-ndad.onrender.com"
HOME_URL = "https://kibreabdaniel75-droid.github.io/buna-game-zone/"
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.environ.get("SUPABASE_SECRET_KEY")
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


async def send_message(chat_id, message, keyboard=None):
    data = {
        "chat_id": chat_id,
        "text": message
    }

    if keyboard:
        data["reply_markup"] = keyboard

    await telegram_request("sendMessage", data)


async def open_game(chat_id, name, url):
    await send_message(
        chat_id,
        f"🎮 Open {name} below!",
        {
            "inline_keyboard": [
                [
                    {
                        "text": f"🚀 OPEN {name}",
                        "web_app": {"url": url}
                    }
                ]
            ]
        }
    )


async def open_wallet(chat_id, section):
    await send_message(
        chat_id,
        f"💰 Open Buna Bingo to access your {section}.\n\n"
        "Your wallet is managed through the Buna Bingo app.",
        {
            "inline_keyboard": [
                [
                    {
                        "text": "💰 OPEN BUNA WALLET",
                        "web_app": {"url": BINGO_URL}
                    }
                ]
            ]
        }
    )


@app.get("/health")
async def health():
    return {"status": "Buna Game Zone online"}

@app.get("/wallet-health")
async def wallet_health():
    if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
        raise HTTPException(
            status_code=503,
            detail="Supabase environment variables missing"
        )

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                f"{SUPABASE_URL}/rest/v1/wallet_players",
                params={"select": "id", "limit": "1"},
                headers={
                    "apikey": SUPABASE_SECRET_KEY
                }
            )

        if response.status_code == 200:
            return {
                "status": "connected",
                "database": "Buna Game Wallet"
            }

        raise HTTPException(
            status_code=502,
            detail=f"Supabase returned HTTP {response.status_code}"
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Could not reach Supabase"
        )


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
    text = message.get("text", "").strip()

    if not chat_id or not text:
        return {"ok": True}

    # Read Telegram commands, including commands with bot usernames
    command = text.split()[0].split("@")[0].lower()

    # MAIN MENU
    if command == "/start" or text == "🏠 ዋና ማውጫ":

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

        await send_message(
            chat_id,
            (
                "☕ እንኳን ወደ ቡና ጌም ዞን "
                "በደህና መጡ! 🎮\n\n"
                "የሚፈልጉትን ጨዋታ ይምረጡ።\n\n"
                "🎱 ቡና ቢንጎ\n"
                "🎯 ቡና ኬኖ\n\n"
                "መልካም ዕድል! 🍀"
            ),
            reply_keyboard
        )

        await send_message(
            chat_id,
            "☕ BUNA GAME ZONE\n\n"
            "Use the Menu button to access games and wallet commands."
        )

    # GAMES
    elif command == "/games":
        await send_message(
            chat_id,
            "🎮 CHOOSE YOUR GAME",
            {
                "inline_keyboard": [
                    [
                        {
                            "text": "🎱 BUNA BINGO",
                            "web_app": {"url": BINGO_URL}
                        }
                    ],
                    [
                        {
                            "text": "🎯 BUNA KENO",
                            "web_app": {"url": KENO_URL}
                        }
                    ]
                ]
            }
        )

    # BINGO
    elif command == "/bingo":
        await open_game(chat_id, "BUNA BINGO", BINGO_URL)

    # KENO
    elif command == "/keno":
        await open_game(chat_id, "BUNA KENO", KENO_URL)

    # BALANCE
    elif command == "/balance":
        await open_wallet(chat_id, "balance")

    # DEPOSIT
    elif command == "/deposit":
        await open_wallet(chat_id, "deposit")

    # WITHDRAW
    elif command == "/withdraw":
        await open_wallet(chat_id, "withdrawal")

    # TRANSACTION HISTORY
    elif command == "/history":
        await open_wallet(chat_id, "transaction history")

    # ABOUT GAMES
    elif command == "/about" or text == "ℹ️ ስለ ጨዋታዎች":
        await send_message(
            chat_id,
            (
                "☕ ቡና ጌም ዞን\n\n"
                "🎱 ቡና ቢንጎ\n"
                "🎯 ቡና ኪኖ\n\n"
                "ከምናሌው የሚፈልጉትን "
                "ጨዋታ ይምረጡ።"
            )
        )

    # SUPPORT
    elif command == "/support" or text == "📞 ድጋፍ":
        await send_message(
            chat_id,
            "ለእገዛ @bunabingoosupport ያነጋግሩ።"
        )

    return {"ok": True}
