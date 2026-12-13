
import os
import httpx
import hmac
import hashlib
import time
import json

from urllib.parse import parse_qsl
from fastapi import FastAPI, Request, HTTPException

app = FastAPI(title="Buna Game Zone")

# ==========================================
# ENVIRONMENT VARIABLES
# ==========================================

BOT_TOKEN = os.environ.get("BOT_TOKEN")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.environ.get("SUPABASE_SECRET_KEY")

# ==========================================
# GAME URLS
# ==========================================

BINGO_URL = "https://buna-bingo-backend.kibreabdaniel75.workers.dev/"
KENO_URL = "https://keno-ndad.onrender.com"
HOME_URL = "https://kibreabdaniel75-droid.github.io/buna-game-zone/"

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"


# ==========================================
# TELEGRAM API
# ==========================================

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


# ==========================================
# GAME LAUNCH
# ==========================================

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


# ==========================================
# WALLET MENU MESSAGE
# ==========================================

async def wallet_message(chat_id, section):

    await send_message(
        chat_id,
        (
            f"☕ BUNA WALLET\n\n"
            f"Your {section} feature is being prepared.\n\n"
            "Your new Buna Game Wallet will support "
            "Main Balance, Bonus Balance, deposits, "
            "withdrawals and promo codes."
        ),
        {
            "inline_keyboard": [
                [
                    {
                        "text": "🎮 BUNA GAME ZONE",
                        "web_app": {"url": HOME_URL}
                    }
                ]
            ]
        }
    )


# ==========================================
# TELEGRAM MINI APP AUTHENTICATION
# ==========================================

def verify_telegram_init_data(init_data):

    if not BOT_TOKEN or not init_data:
        return None

    try:

        data = dict(
            parse_qsl(
                init_data,
                keep_blank_values=True
            )
        )

        received_hash = data.pop("hash", None)

        if not received_hash:
            return None

        data_check_string = "\n".join(
            f"{key}={value}"
            for key, value in sorted(data.items())
        )

        secret_key = hmac.new(
            b"WebAppData",
            BOT_TOKEN.encode(),
            hashlib.sha256
        ).digest()

        calculated_hash = hmac.new(
            secret_key,
            data_check_string.encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(
            calculated_hash,
            received_hash
        ):
            return None

        auth_date = int(data.get("auth_date", 0))

        current_time = int(time.time())

        if auth_date > current_time + 60:
            return None

        if current_time - auth_date > 86400:
            return None

        user = json.loads(
            data.get("user", "{}")
        )

        if not user.get("id"):
            return None

        return user

    except (ValueError, TypeError, json.JSONDecodeError):

        return None


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/health")
async def health():

    return {
        "status": "Buna Game Zone online"
    }


# ==========================================
# SUPABASE CONNECTION TEST
# ==========================================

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
                params={
                    "select": "id",
                    "limit": "1"
                },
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


# ==========================================
# AUTOMATIC WALLET REGISTRATION
# ==========================================

@app.post("/api/wallet/register")
async def register_wallet(request: Request):

    if not SUPABASE_URL or not SUPABASE_SECRET_KEY:

        raise HTTPException(
            status_code=503,
            detail="Wallet database unavailable"
        )

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid request body")

    init_data = body.get("initData", "")

    user = verify_telegram_init_data(init_data)

    if not user:

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired Telegram authentication"
        )

    telegram_id = user["id"]

    telegram_name = " ".join(
        part for part in [
            user.get("first_name", ""),
            user.get("last_name", "")
        ] if part
    ) or user.get("username", "Telegram Player")

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=representation"
    }

    async with httpx.AsyncClient(timeout=20) as client:

        # REGISTER OR FIND PLAYER

        player_response = await client.post(
            f"{SUPABASE_URL}/rest/v1/wallet_players",
            params={
                "on_conflict": "telegram_id",
                "select": "id,telegram_id,telegram_name,is_blocked"
            },
            headers=headers,
            json={
                "telegram_id": telegram_id,
                "telegram_name": telegram_name
            }
        )

        if player_response.status_code not in (200, 201):

            raise HTTPException(
                status_code=502,
                detail="Could not register wallet player"
            )

        players = player_response.json()

        if not players:

            raise HTTPException(
                status_code=502,
                detail="Player registration failed"
            )

        player = players[0]

        player_id = player["id"]

        # CHECK BLOCK STATUS

        if player.get("is_blocked"):

            raise HTTPException(
                status_code=403,
                detail="Your Buna Wallet account is blocked"
            )

        # CREATE WALLET IF IT DOES NOT EXIST

        account_response = await client.post(
            f"{SUPABASE_URL}/rest/v1/wallet_accounts",
            params={
                "on_conflict": "player_id"
            },
            headers={
                **headers,
                "Prefer": "resolution=ignore-duplicates,return=minimal"
            },
            json={
                "player_id": player_id,
                "main_balance": 0,
                "bonus_balance": 0
            }
        )

        if account_response.status_code not in (200, 201, 204):

            raise HTTPException(
                status_code=502,
                detail="Could not create player wallet"
            )

        # GET CURRENT WALLET BALANCE

        balance_response = await client.get(
            f"{SUPABASE_URL}/rest/v1/wallet_accounts",
            params={
                "player_id": f"eq.{player_id}",
                "select": "main_balance,bonus_balance"
            },
            headers={
                "apikey": SUPABASE_SECRET_KEY
            }
        )

        if balance_response.status_code != 200:

            raise HTTPException(
                status_code=502,
                detail="Could not retrieve wallet balance"
            )

        balances = balance_response.json()

        if not balances:

            raise HTTPException(
                status_code=502,
                detail="Wallet account not found"
            )

        return {
            "success": True,
            "message": "Buna Wallet registered successfully",
            "player": {
                "id": player_id,
                "telegram_id": telegram_id,
                "name": telegram_name
            },
            "wallet": balances[0]
        }


# ==========================================
# TELEGRAM BOT WEBHOOK
# ==========================================

@app.post("/webhook")
async def webhook(request: Request):

    if not BOT_TOKEN:

        raise HTTPException(
            500,
            "Bot token is missing"
        )

    if WEBHOOK_SECRET:

        supplied_secret = request.headers.get(
            "X-Telegram-Bot-Api-Secret-Token",
            ""
        )

        if supplied_secret != WEBHOOK_SECRET:

            raise HTTPException(
                403,
                "Invalid webhook secret"
            )

    update = await request.json()

    message = update.get("message", {})

    if not message:
        return {"ok": True}

    chat_id = message.get("chat", {}).get("id")
    text = message.get("text", "").strip()

    if not chat_id or not text:
        return {"ok": True}

    command = text.split()[0].split("@")[0].lower()

    # ======================================
    # START
    # ======================================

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
            "🎮 CHOOSE YOUR GAME",
            {
                "inline_keyboard": [
                    [
                        {
                            "text": "🚀 Open App / ዞን ክፈት",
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
        )


    # ======================================
    # GAMES
    # ======================================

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

    # ======================================
    # BINGO
    # ======================================

    elif command == "/bingo":

        await open_game(
            chat_id,
            "BUNA BINGO",
            BINGO_URL
        )

    # ======================================
    # KENO
    # ======================================

    elif command == "/keno":

        await open_game(
            chat_id,
            "BUNA KENO",
            KENO_URL
        )

    # ======================================
    # BALANCE
    # ======================================

    elif command == "/balance":

        await wallet_message(
            chat_id,
            "balance"
        )

    # ======================================
    # DEPOSIT
    # ======================================

    elif command == "/deposit":

        await wallet_message(
            chat_id,
            "deposit"
        )

    # ======================================
    # WITHDRAW
    # ======================================

    elif command == "/withdraw":

        await wallet_message(
            chat_id,
            "withdrawal"
        )

    # ======================================
    # HISTORY
    # ======================================

    elif command == "/history":

        await wallet_message(
            chat_id,
            "transaction history"
        )

    # ======================================
    # ABOUT
    # ======================================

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

    # ======================================
    # SUPPORT
    # ======================================

    elif command == "/support" or text == "📞 ድጋፍ":

        await send_message(
            chat_id,
            "ለእገዛ @bunabingoosupport ያነጋግሩ။"
        )

    return {"ok": True}
