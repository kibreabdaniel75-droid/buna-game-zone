
import os
import httpx
import hmac
import hashlib
import time
import json

from urllib.parse import parse_qsl
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Buna Game Zone")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://kibreabdaniel75-droid.github.io"
    ],
    allow_credentials=False,
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["Content-Type"]
)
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
CHANNEL_USERNAME = "@bunabingoo"
CHANNEL_URL = "https://t.me/bunabingoo"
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

async def check_channel_membership(telegram_id):
    result = await telegram_request(
        "getChatMember",
        {
            "chat_id": CHANNEL_USERNAME,
            "user_id": telegram_id
        }
    )

    if not result.get("ok"):
        return False

    member = result.get("result", {})
    status = member.get("status")

    return (
        status in ["creator", "administrator", "member"]
        or (
            status == "restricted"
            and member.get("is_member") is True
        )
    )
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
        raise HTTPException(503, "Wallet database unavailable")

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid request body")

    user = verify_telegram_init_data(
        body.get("initData", "")
    )

    if not user:
        raise HTTPException(
            401,
            "Invalid or expired Telegram authentication"
        )

    telegram_id = user["id"]

    # VERIFY CHANNEL MEMBERSHIP

    joined = await check_channel_membership(telegram_id)

    if not joined:
        raise HTTPException(
            403,
            "Please join the Buna channel first"
        )

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}"
    }

    async with httpx.AsyncClient(timeout=20) as client:

        # FIND EXISTING REGISTERED PLAYER

        response = await client.get(
            f"{SUPABASE_URL}/rest/v1/wallet_players",
            params={
                "telegram_id": f"eq.{telegram_id}",
                "select": "id,telegram_id,telegram_name,phone_number,is_blocked"
            },
            headers=headers
        )

        if response.status_code != 200:
            raise HTTPException(
                502,
                "Could not check wallet registration"
            )

        players = response.json()

        if not players or not players[0].get("phone_number"):
            raise HTTPException(
                403,
                "Please complete registration through the Telegram bot"
            )

        player = players[0]

        if player.get("is_blocked"):
            raise HTTPException(
                403,
                "Your Buna Wallet account is blocked"
            )

        player_id = player["id"]

        # CHECK ADMIN STATUS

        admin_response = await client.get(
            f"{SUPABASE_URL}/rest/v1/wallet_admins",
            params={
                "telegram_id": f"eq.{telegram_id}",
                "is_active": "eq.true",
                "select": "telegram_id"
            },
            headers=headers
        )

        is_admin = (
            admin_response.status_code == 200
            and len(admin_response.json()) > 0
        )

        # FIND EXISTING WALLET

        account_response = await client.get(
            f"{SUPABASE_URL}/rest/v1/wallet_accounts",
            params={
                "player_id": f"eq.{player_id}",
                "select": "main_balance,bonus_balance"
            },
            headers=headers
        )

        if account_response.status_code != 200:
            raise HTTPException(
                502,
                "Could not retrieve wallet"
            )

        accounts = account_response.json()

        if not accounts:
            raise HTTPException(
                404,
                "Wallet account not found"
            )

        return {
            "success": True,
            "message": "Wallet verified successfully",
            "is_admin": is_admin,
            "player": {
                "id": player_id,
                "telegram_id": telegram_id,
                "name": player["telegram_name"]
            },
            "wallet": accounts[0]
        }


    

# ==========================================
# BUNA WALLET ADMIN HELPERS
# ==========================================

async def is_wallet_admin(telegram_id):
    if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
        return False

    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(
            f"{SUPABASE_URL}/rest/v1/wallet_admins",
            params={
                "telegram_id": f"eq.{telegram_id}",
                "is_active": "eq.true",
                "select": "telegram_id"
            },
            headers={
                "apikey": SUPABASE_SECRET_KEY,
                "Authorization": f"Bearer {SUPABASE_SECRET_KEY}"
            }
        )

    return (
        response.status_code == 200
        and len(response.json()) > 0
    )


async def show_admin_menu(chat_id):
    await send_message(
        chat_id,
        "☕ BUNA WALLET ADMIN PANEL\n\n"
        "Choose what you want to review:",
        {
            "inline_keyboard": [
                [{
                    "text": "💰 Pending Deposits",
                    "callback_data": "admin:deposits"
                }],
                [{
                    "text": "💸 Pending Withdrawals",
                    "callback_data": "admin:withdrawals"
                }]
            ]
        }
    )


async def show_pending_requests(chat_id, request_type):
    if request_type == "deposits":
        table = "wallet_deposits"
        fields = (
            "id,player_id,amount,payment_method,"
            "payment_reference,status,created_at"
        )
    elif request_type == "withdrawals":
        table = "wallet_withdrawals"
        fields = (
            "id,player_id,amount,payment_method,"
            "account_name,account_number,status,created_at"
        )
    else:
        return

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}"
    }

    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(
            f"{SUPABASE_URL}/rest/v1/{table}",
            params={
                "status": "eq.pending",
                "select": fields,
                "order": "created_at.asc",
                "limit": "20"
            },
            headers=headers
        )

    if response.status_code != 200:
        await send_message(chat_id, "⚠️ Could not load requests.")
        return

    requests = response.json()

    if not requests:
        await send_message(
            chat_id,
            f"✅ No pending {request_type}."
        )
        return

    for item in requests:
        request_id = item["id"]

        if request_type == "deposits":
            details = (
                "💰 DEPOSIT REQUEST\n\n"
                f"Amount: {item['amount']} ETB\n"
                f"Method: {item.get('payment_method', '-')}\n"
                f"Reference: {item.get('payment_reference', '-')}\n"
                f"Player ID: {item['player_id']}\n"
                f"Request ID: {request_id}"
            )
            prefix = "deposit"
        else:
            details = (
                "💸 WITHDRAWAL REQUEST\n\n"
                f"Amount: {item['amount']} ETB\n"
                f"Method: {item.get('payment_method', '-')}\n"
                f"Account name: {item.get('account_name', '-')}\n"
                f"Account number: {item.get('account_number', '-')}\n"
                f"Player ID: {item['player_id']}\n"
                f"Request ID: {request_id}"
            )
            prefix = "withdrawal"

        await send_message(
            chat_id,
            details,
            {
                "inline_keyboard": [
                    [
                        {
                            "text": "✅ Approve",
                            "callback_data": f"admin:approve:{prefix}:{request_id}"
                        },
                        {
                            "text": "❌ Reject",
                            "callback_data": f"admin:reject:{prefix}:{request_id}"
                        }
                    ]
                ]
            }
        )


async def review_admin_request(
    request_id,
    admin_id,
    request_type,
    decision
):
    function_name = (
        "review_wallet_deposit"
        if request_type == "deposit"
        else "review_wallet_withdrawal"
    )

    payload = {
        "p_request_id": request_id,
        "p_admin_id": admin_id,
        "p_decision": decision,
        "p_note": f"Reviewed by Telegram admin {admin_id}"
    }

    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            f"{SUPABASE_URL}/rest/v1/rpc/{function_name}",
            headers={
                "apikey": SUPABASE_SECRET_KEY,
                "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
                "Content-Type": "application/json"
            },
            json=payload
        )

    if response.status_code not in (200, 201):
        return False, response.text

    return True, response.json()


async def complete_admin_withdrawal(
    request_id,
    admin_id
):
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            f"{SUPABASE_URL}/rest/v1/rpc/complete_wallet_withdrawal",
            headers={
                "apikey": SUPABASE_SECRET_KEY,
                "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "p_request_id": request_id,
                "p_admin_id": admin_id,
                "p_note": f"Payment manually completed by admin {admin_id}"
            }
        )

    if response.status_code not in (200, 201):
        return False, response.text

    return True, response.json()

# ==========================================
# WALLET ADMIN - DEPOSIT API
# ==========================================

@app.post("/api/admin/deposits/pending")
async def admin_pending_deposits(request: Request):

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid request body")

    user = verify_telegram_init_data(
        body.get("initData", "")
    )

    if not user:
        raise HTTPException(401, "Invalid Telegram authentication")

    telegram_id = user["id"]

    if not await is_wallet_admin(telegram_id):
        raise HTTPException(403, "Admin access denied")

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}"
    }

    async with httpx.AsyncClient(timeout=20) as client:

        response = await client.get(
            f"{SUPABASE_URL}/rest/v1/wallet_deposits",
            params={
                "status": "eq.pending",
                "select": "id,player_id,amount,payment_method,payment_reference,status,created_at",
                "order": "created_at.desc",
                "limit": "50"
            },
            headers=headers
        )

        if response.status_code != 200:
            raise HTTPException(
                502,
                "Could not retrieve pending deposits"
            )

        return {
            "success": True,
            "deposits": response.json()
        }


@app.post("/api/admin/deposits/review")
async def admin_review_deposit(request: Request):

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid request body")

    user = verify_telegram_init_data(
        body.get("initData", "")
    )

    if not user:
        raise HTTPException(401, "Invalid Telegram authentication")

    telegram_id = user["id"]

    if not await is_wallet_admin(telegram_id):
        raise HTTPException(403, "Admin access denied")

    request_id = body.get("request_id")
    decision = body.get("decision")

    if not request_id:
        raise HTTPException(400, "Deposit request ID is required")

    if decision not in ("approved", "rejected"):
        raise HTTPException(400, "Invalid decision")

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=20) as client:

        response = await client.post(
            f"{SUPABASE_URL}/rest/v1/rpc/review_wallet_deposit",
            headers=headers,
            json={
                "p_request_id": request_id,
                "p_admin_id": telegram_id,
                "p_decision": decision,
                "p_note": "Reviewed through Buna Game Zone Admin Panel"
            }
        )

        if response.status_code not in (200, 201):
            raise HTTPException(
                400,
                "Deposit review failed. Check request status and try again."
            )

        return {
            "success": True,
            "result": response.json()
        }

# ==========================================
# WALLET ADMIN - WITHDRAWAL API
# ==========================================

@app.post("/api/admin/withdrawals/pending")
async def admin_pending_withdrawals(request: Request):

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid request body")

    user = verify_telegram_init_data(body.get("initData", ""))

    if not user:
        raise HTTPException(401, "Invalid Telegram authentication")

    telegram_id = user["id"]

    if not await is_wallet_admin(telegram_id):
        raise HTTPException(403, "Admin access denied")

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}"
    }

    async with httpx.AsyncClient(timeout=20) as client:

        response = await client.get(
            f"{SUPABASE_URL}/rest/v1/wallet_withdrawals",
            params={
                "status": "in.(pending,approved)",
                "select": "id,player_id,amount,payment_method,account_name,account_number,status,created_at",
                "order": "created_at.desc",
                "limit": "50"
            },
            headers=headers
        )

        if response.status_code != 200:
            raise HTTPException(
                502,
                "Could not retrieve pending withdrawals"
            )

        return {
            "success": True,
            "withdrawals": response.json()
        }


@app.post("/api/admin/withdrawals/review")
async def admin_review_withdrawal(request: Request):

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid request body")

    user = verify_telegram_init_data(body.get("initData", ""))

    if not user:
        raise HTTPException(401, "Invalid Telegram authentication")

    telegram_id = user["id"]

    if not await is_wallet_admin(telegram_id):
        raise HTTPException(403, "Admin access denied")

    request_id = body.get("request_id")
    decision = body.get("decision")

    if not request_id:
        raise HTTPException(400, "Withdrawal request ID is required")

    if decision not in ("approved", "rejected"):
        raise HTTPException(400, "Invalid decision")

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=20) as client:

        response = await client.post(
            f"{SUPABASE_URL}/rest/v1/rpc/review_wallet_withdrawal",
            headers=headers,
            json={
                "p_request_id": request_id,
                "p_admin_id": telegram_id,
                "p_decision": decision,
                "p_note": "Reviewed through Buna Game Zone Admin Panel"
            }
        )

        if response.status_code not in (200, 201):
            raise HTTPException(
                400,
                "Withdrawal review failed. Check request status and balance."
            )

        return {
            "success": True,
            "result": response.json()
        }


@app.post("/api/admin/withdrawals/complete")
async def admin_complete_withdrawal(request: Request):

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid request body")

    user = verify_telegram_init_data(body.get("initData", ""))

    if not user:
        raise HTTPException(401, "Invalid Telegram authentication")

    telegram_id = user["id"]

    if not await is_wallet_admin(telegram_id):
        raise HTTPException(403, "Admin access denied")

    request_id = body.get("request_id")

    if not request_id:
        raise HTTPException(400, "Withdrawal request ID is required")

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=20) as client:

        response = await client.post(
            f"{SUPABASE_URL}/rest/v1/rpc/complete_wallet_withdrawal",
            headers=headers,
            json={
                "p_request_id": request_id,
                "p_admin_id": telegram_id,
                "p_note": "Payment sent and marked paid through Admin Panel"
            }
        )

        if response.status_code not in (200, 201):
            raise HTTPException(
                400,
                "Could not complete withdrawal"
            )

        return {
            "success": True,
            "result": response.json()
        }


@app.post("/api/admin/players/search")
async def admin_search_players(request: Request):
    body = await request.json()
    init_data = body.get("initData", "")

    user = verify_telegram_init_data(init_data)
    telegram_id = user.get("id")

    if not await is_wallet_admin(telegram_id):
        raise HTTPException(status_code=403, detail="Admin access required")

    query = str(body.get("query", "")).strip()

    if not query:
        return {"success": True, "players": []}

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}"
    }

    url = f"{SUPABASE_URL}/rest/v1/wallet_players"

    params = {
        "select": "id,telegram_id,telegram_name,phone_number,is_blocked,created_at",
        "limit": "30",
        "order": "created_at.desc"
    }

    if query.isdigit():
        params["telegram_id"] = f"eq.{query}"
    else:
        safe_query = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        params["telegram_name"] = f"ilike.*{safe_query}*"

    response = await httpx.AsyncClient().get(
        url, headers=headers, params=params, timeout=20
    )

    if response.status_code != 200:
        raise HTTPException(status_code=500, detail="Player search failed")

    players = response.json()

    for player in players:
        account_response = await httpx.AsyncClient().get(
            f"{SUPABASE_URL}/rest/v1/wallet_accounts",
            headers=headers,
            params={
                "select": "main_balance,bonus_balance",
                "player_id": f"eq.{player['id']}",
                "limit": "1"
            },
            timeout=20
        )

        accounts = account_response.json() if account_response.status_code == 200 else []
        player["main_balance"] = accounts[0]["main_balance"] if accounts else 0
        player["bonus_balance"] = accounts[0]["bonus_balance"] if accounts else 0

    return {"success": True, "players": players}


@app.post("/api/admin/wallet/adjust")
async def admin_adjust_wallet(request: Request):
    body = await request.json()
    init_data = body.get("initData", "")

    user = verify_telegram_init_data(init_data)
    admin_id = user.get("id")

    if not await is_wallet_admin(admin_id):
        raise HTTPException(status_code=403, detail="Admin access required")

    player_id = str(body.get("player_id", "")).strip()
    action = str(body.get("action", "")).strip().lower()
    balance_type = str(body.get("balance_type", "")).strip().lower()
    reason = str(body.get("reason", "")).strip()

    try:
        amount = float(body.get("amount"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid amount")

    if not player_id:
        raise HTTPException(status_code=400, detail="Player ID required")

    if action not in ("credit", "debit"):
        raise HTTPException(status_code=400, detail="Invalid action")

    if balance_type not in ("main", "bonus"):
        raise HTTPException(status_code=400, detail="Invalid balance type")

    if not amount > 0 or amount == float("inf"):
        raise HTTPException(status_code=400, detail="Amount must be greater than zero")

    if not reason or len(reason) > 500:
        raise HTTPException(status_code=400, detail="A reason is required (maximum 500 characters)")

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "p_player_id": player_id,
        "p_admin_id": admin_id,
        "p_action": action,
        "p_balance_type": balance_type,
        "p_amount": amount,
        "p_reason": reason
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{SUPABASE_URL}/rest/v1/rpc/admin_adjust_wallet",
            headers=headers,
            json=payload,
            timeout=20
        )

    if response.status_code != 200:
        try:
            error = response.json()
            detail = error.get("message", "Wallet adjustment failed")
        except Exception:
            detail = "Wallet adjustment failed"

        raise HTTPException(status_code=400, detail=detail)

    result = response.json()

    return {
        "success": True,
        "result": result
    }


@app.post("/api/admin/players/block")
async def admin_block_player(request: Request):
    body = await request.json()
    init_data = body.get("initData", "")

    user = verify_telegram_init_data(init_data)
    admin_id = user.get("id")

    if not await is_wallet_admin(admin_id):
        raise HTTPException(status_code=403, detail="Admin access required")

    player_id = str(body.get("player_id", "")).strip()
    blocked = body.get("blocked")

    if not player_id or not isinstance(blocked, bool):
        raise HTTPException(status_code=400, detail="Invalid player information")

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation"
    }

    response = await httpx.AsyncClient().patch(
        f"{SUPABASE_URL}/rest/v1/wallet_players",
        headers=headers,
        params={"id": f"eq.{player_id}"},
        json={"is_blocked": blocked},
        timeout=20
    )

    if response.status_code not in (200, 204):
        raise HTTPException(status_code=500, detail="Could not update player")

    updated = response.json() if response.status_code == 200 else []

    if not updated:
        raise HTTPException(status_code=404, detail="Player not found")

    return {
        "success": True,
        "message": "Player blocked" if blocked else "Player unblocked"
    }

@app.post("/api/admin/players/transactions")
async def admin_player_transactions(request: Request):
    body = await request.json()
    init_data = body.get("initData", "")

    user = verify_telegram_init_data(init_data)
    admin_id = user.get("id")

    if not await is_wallet_admin(admin_id):
        raise HTTPException(status_code=403, detail="Admin access required")

    player_id = str(body.get("player_id", "")).strip()

    if not player_id:
        raise HTTPException(status_code=400, detail="Player ID is required")

    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}"
    }

    response = await httpx.AsyncClient().get(
        f"{SUPABASE_URL}/rest/v1/wallet_transactions",
        headers=headers,
        params={
            "select": "id,transaction_type,balance_type,amount,reference,description,status,created_at",
            "player_id": f"eq.{player_id}",
            "order": "created_at.desc",
            "limit": "50"
        },
        timeout=20
    )

    if response.status_code != 200:
        raise HTTPException(status_code=500, detail="Could not load transactions")

    return {
        "success": True,
        "transactions": response.json()
    }


# ==========================================
# TELEGRAM BOT WEBHOOK
# ==========================================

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

    # ======================================
    # CHANNEL VERIFICATION BUTTON
    # ======================================

    callback = update.get("callback_query")

    if callback:
        callback_data = callback.get("data")
        telegram_user = callback.get("from", {})
        telegram_id = telegram_user.get("id")
        chat_id = callback.get("message", {}).get(
            "chat", {}
        ).get("id")

        await telegram_request(
            "answerCallbackQuery",
            {"callback_query_id": callback["id"]}
        )

        
        # ======================================
        # ADMIN PANEL CALLBACKS
        # ======================================

        if callback_data and callback_data.startswith("admin:"):

            if not await is_wallet_admin(telegram_id):
                await send_message(
                    chat_id,
                    "⛔ You are not authorized to use the admin panel."
                )
                return {"ok": True}

            if callback_data == "admin:deposits":
                await show_pending_requests(chat_id, "deposits")
                return {"ok": True}

            if callback_data == "admin:withdrawals":
                await show_pending_requests(chat_id, "withdrawals")
                return {"ok": True}

            parts = callback_data.split(":")

            if len(parts) == 4:
                action = parts[1]
                request_type = parts[2]
                request_id = parts[3]

                if action in ("approve", "reject") and request_type in (
                    "deposit", "withdrawal"
                ):

                    decision = (
                        "approved" if action == "approve"
                        else "rejected"
                    )

                    success, result = await review_admin_request(
                        request_id,
                        telegram_id,
                        request_type,
                        decision
                    )

                    if success:
                        await send_message(
                            chat_id,
                            f"✅ {request_type.title()} "
                            f"{decision} successfully.\n\n"
                            f"Amount: {result.get('amount')} ETB"
                        )

                        if (
                            request_type == "withdrawal"
                            and decision == "approved"
                        ):
                            await send_message(
                                chat_id,
                                "💸 Withdrawal approved.\n"
                                "After manually sending the payment, "
                                "confirm it below.",
                                {
                                    "inline_keyboard": [[
                                        {
                                            "text": "✅ Mark as Paid",
                                            "callback_data":
                                                f"admin:complete:withdrawal:{request_id}"
                                        }
                                    ]]
                                }
                            )
                    else:
                        await send_message(
                            chat_id,
                            "⚠️ Request could not be processed.\n"
                            "It may already have been reviewed."
                        )

                    return {"ok": True}

                if action == "complete" and request_type == "withdrawal":

                    success, result = await complete_admin_withdrawal(
                        request_id,
                        telegram_id
                    )

                    if success:
                        await send_message(
                            chat_id,
                            "✅ Withdrawal marked as completed.\n"
                            f"Amount: {result.get('amount')} ETB"
                        )
                    else:
                        await send_message(
                            chat_id,
                            "⚠️ Could not complete this withdrawal. "
                            "Check its status."
                        )

                    return {"ok": True}

            return {"ok": True}

        if callback_data == "verify_channel":

            joined = await check_channel_membership(
                telegram_id
            )

            if joined:

                contact_keyboard = {
                    "keyboard": [
                        [{
                            "text": "📱 ስልክ ቁጥሬን አጋራ",
                            "request_contact": True
                        }]
                    ],
                    "resize_keyboard": True,
                    "one_time_keyboard": True
                }

                await send_message(
                    chat_id,
                    "✅ የቻናሉ አባልነትዎ ተረጋግጧል!\n\n"
                    "ምዝገባዎን ለመቀጠል "
                    "የራስዎን የTelegram ስልክ ቁጥር ያጋሩ።",
                    contact_keyboard
                )

            else:
                await send_message(
                    chat_id,
                    "❌ ገና ቻናላችንን አልተቀላቀሉም።\n\n"
                    "እባክዎ @bunabingoo ይቀላቀሉና "
                    "እንደገና ይሞክሩ።",
                    {
                        "inline_keyboard": [
                            [{
                                "text": "📢 ቻናሉን ይቀላቀሉ",
                                "url": CHANNEL_URL
                            }],
                            [{
                                "text": "✅ ተቀላቅያለሁ",
                                "callback_data": "verify_channel"
                            }]
                        ]
                    }
                )

        return {"ok": True}

    # ======================================
    # NORMAL MESSAGES
    # ======================================

    message = update.get("message", {})

    if not message:
        return {"ok": True}

    chat_id = message.get("chat", {}).get("id")
    text = message.get("text", "").strip()

    if not chat_id:
        return {"ok": True}

    
    # ======================================
    # CONTACT SHARING AND WALLET REGISTRATION
    # ======================================

    contact = message.get("contact")

    if contact:
        sender = message.get("from", {})
        sender_id = sender.get("id")

        # CHECK THAT IT IS THE USER'S OWN CONTACT

        if contact.get("user_id") != sender_id:
            await send_message(
                chat_id,
                "❌ እባክዎ የራስዎን ስልክ ቁጥር ብቻ ያጋሩ።"
            )
            return {"ok": True}

        phone_number = contact.get("phone_number")

        if not phone_number:
            await send_message(
                chat_id,
                "❌ የስልክ ቁጥርዎን ማግኘት አልተቻለም።"
            )
            return {"ok": True}

        # VERIFY CHANNEL MEMBERSHIP AGAIN

        joined = await check_channel_membership(sender_id)

        if not joined:
            await send_message(
                chat_id,
                "❌ ለመቀጠል ቻናላችንን መቀላቀል አለብዎት።"
            )
            return {"ok": True}

        if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
            await send_message(
                chat_id,
                "⚠️ የWallet አገልግሎት ለጊዜው አይገኝም።"
            )
            return {"ok": True}

        telegram_name = " ".join(
            part for part in [
                sender.get("first_name", ""),
                sender.get("last_name", "")
            ] if part
        ) or "Telegram Player"

        headers = {
            "apikey": SUPABASE_SECRET_KEY,
            "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=representation"
        }

        async with httpx.AsyncClient(timeout=20) as client:

            # SAVE PLAYER DETAILS

            player_response = await client.post(
                f"{SUPABASE_URL}/rest/v1/wallet_players",
                params={
                    "on_conflict": "telegram_id",
                    "select": "id,telegram_id,telegram_name,phone_number,is_blocked"
                },
                headers=headers,
                json={
                    "telegram_id": sender_id,
                    "telegram_name": telegram_name,
                    "phone_number": phone_number
                }
            )

            if player_response.status_code not in (200, 201):
                await send_message(
                    chat_id,
                    "❌ ምዝገባዎን ማጠናቀቅ አልተቻለም። "
                    "እባክዎ ቆይተው እንደገና ይሞክሩ።"
                )
                return {"ok": True}

            players = player_response.json()

            if not players:
                await send_message(
                    chat_id,
                    "❌ ምዝገባዎ አልተሳካም።"
                )
                return {"ok": True}

            player = players[0]

            if player.get("is_blocked"):
                await send_message(
                    chat_id,
                    "⛔ የBuna Wallet መለያዎ ታግዷል። "
                    "ለእገዛ @bunabingoosupport ያነጋግሩ።"
                )
                return {"ok": True}

            player_id = player["id"]

            # CREATE WALLET WITHOUT RESETTING EXISTING BALANCES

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
                await send_message(
                    chat_id,
                    "⚠️ የWallet መለያዎን መፍጠር አልተቻለም።"
                )
                return {"ok": True}

        
        await send_message(
            chat_id,
            (
                "🔥 ምዝገባዎ በተሳካ ሁኔታ ተጠናቋል! "
                "BUNA GAMES! 🎮\n\n"
                "የሚፈልጉትን ጨዋታ ይምረጡ።\n\n"
                "🎱 ቡና ቢንጎ\n"
                "🎯 ቡና ኬኖ\n\n"
                "መልካም ዕድል! 🍀"
            )
        )

        await send_message(
            chat_id,
            "🎮 CHOOSE YOUR GAME",
            {
                "inline_keyboard": [
                    [{
                        "text": "🚀 Open App / ዞን ክፈት",
                        "web_app": {"url": HOME_URL}
                    }],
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

        return {"ok": True}


    if not text:
        return {"ok": True}

    command = text.split()[0].split("@")[0].lower()

    # ======================================
    # ADMIN COMMAND
    # ======================================

    if command == "/admin":

        sender_id = message.get("from", {}).get("id")

        if not await is_wallet_admin(sender_id):
            await send_message(
                chat_id,
                "⛔ You are not authorized to use the admin panel."
            )
            return {"ok": True}

        await show_admin_menu(chat_id)
        return {"ok": True}

    
    # ======================================
    # START
    # ======================================

    if command == "/start" or text == "🏠 ዋና ማውጫ":

        welcome_message = (
            "👋 ወደ Buna Game Zone እንኳን "
            "በደህና መጡ!\n\n"
            "ቀጥለው ለመሄድ መጀመሪያ "
            "የTelegram ቻናላችንን ይቀላቀሉ።\n\n"
            "ቻናሉን ከተቀላቀሉ በኋላ "
            "«ተቀላቅያለሁ» የሚለውን ይጫኑ።\n\n"
            "✅ ቦቱ የቻናሉን አባልነትዎን ያረጋግጣል።"
        )

        join_keyboard = {
            "inline_keyboard": [
                [{
                    "text": "📢 ቻናሉን ይቀላቀሉ",
                    "url": CHANNEL_URL
                }],
                [{
                    "text": "✅ ተቀላቅያለሁ",
                    "callback_data": "verify_channel"
                }]
            ]
        }

        await send_message(
            chat_id,
            welcome_message,
            join_keyboard
        )

    # ======================================
    # GAMES
    # ======================================

    elif command == "/games":

        await send_message(
            chat_id,
            "🎮 የሚፈልጉትን ጨዋታ ይምረጡ።",
            {
                "inline_keyboard": [
                    [{
                        "text": "🎱 ቡና ቢንጎ",
                        "web_app": {"url": BINGO_URL}
                    }],
                    [{
                        "text": "🎯 ቡና ኬኖ",
                        "web_app": {"url": KENO_URL}
                    }]
                ]
            }
        )

    # ======================================
    # BINGO
    # ======================================

    elif command == "/bingo":
        await open_game(chat_id, "BUNA BINGO", BINGO_URL)

    # ======================================
    # KENO
    # ======================================

    elif command == "/keno":
        await open_game(chat_id, "BUNA KENO", KENO_URL)

    # ======================================
    # BALANCE
    # ======================================

    elif command == "/balance":
        await wallet_message(chat_id, "ቀሪ ሂሳብ")

    # ======================================
    # DEPOSIT
    # ======================================

    elif command == "/deposit":
        await wallet_message(chat_id, "ገንዘብ ማስገባት")

    # ======================================
    # WITHDRAW
    # ======================================

    elif command == "/withdraw":
        await wallet_message(chat_id, "ገንዘብ ማውጣት")

    # ======================================
    # HISTORY
    # ======================================

    elif command == "/history":
        await wallet_message(chat_id, "የግብይት ታሪክ")

    # ======================================
    # ABOUT
    # ======================================

    elif command == "/about" or text == "ℹ️ ስለ ጨዋታዎች":

        await send_message(
            chat_id,
            "☕ ቡና ጌም ዞን\n\n"
            "🎱 ቡና ቢንጎ\n"
            "🎯 ቡና ኬኖ\n\n"
            "ከምናሌው የሚፈልጉትን "
            "ጨዋታ ይምረጡ።"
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
