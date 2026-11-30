
import os
import httpx
from fastapi import FastAPI, Request, HTTPException

app = FastAPI()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TIMEWEB_TOKEN = os.getenv("TIMEWEB_API_TOKEN")
AGENT_ID = os.getenv("AGENT_ACCESS_ID")

TIMEWEB_URL = f"https://agent.timeweb.cloud/api/v1/cloud-ai/agents/{AGENT_ID}/call"

@app.get("/")
async def home():
    return {"status": "INVEST AI is running"}

@app.post("/telegram")
async def telegram_webhook(request: Request):
    data = await request.json()

    message = data.get("message", {})
    chat_id = message.get("chat", {}).get("id")
    user_text = message.get("text")

    if not chat_id or not user_text:
        return {"ok": True}

    headers = {
        "Authorization": f"Bearer {TIMEWEB_TOKEN}",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            TIMEWEB_URL,
            headers=headers,
            json={"message": user_text}
        )
        response.raise_for_status()
        answer = response.json().get("message", "Не удалось получить ответ.")

        await client.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            json={"chat_id": chat_id, "text": answer}
        )

    return {"ok": True}
