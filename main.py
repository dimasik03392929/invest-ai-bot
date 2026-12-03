import os
import time
import logging
import threading
import requests
import telebot

from http.server import BaseHTTPRequestHandler, HTTPServer

# =========================
# НАСТРОЙКИ
# =========================

TOKEN = os.getenv("TELEGRAM_TOKEN")
AI_TOKEN = os.getenv("TIMEWEB_AI_TOKEN")

AGENT_ACCESS_ID = "8e75daba-3c59-4428-b68c-b2c83a8c33fe"

PORT = int(os.getenv("PORT", "8080"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

if not TOKEN:
    raise RuntimeError("Не задан TELEGRAM_TOKEN")

if not AI_TOKEN:
    raise RuntimeError("Не задан TIMEWEB_AI_TOKEN")

bot = telebot.TeleBot(TOKEN)

chat_memory = {}

# =========================
# ЗАПРОС К AI TIMEWEB
# =========================

def ask_ai(chat_id, message):

    url = (
        "https://api.timeweb.cloud/api/v1/cloud-ai/"
        f"agents/{AGENT_ACCESS_ID}/call"
    )

    headers = {
        "Authorization": f"Bearer {AI_TOKEN}",
        "Content-Type": "application/json"
    }

    data = {"message": message}

    parent_id = chat_memory.get(chat_id)

    if parent_id:
        data["parent_message_id"] = parent_id

    try:
        logging.info("Отправляем запрос AI-агенту. Chat ID: %s", chat_id)

        response = requests.post(
            url,
            headers=headers,
            json=data,
            timeout=120
        )

        logging.info("AI API HTTP status: %s", response.status_code)

        response.raise_for_status()

        result = response.json()

        answer = result.get("message")

        if not answer:
            logging.error("AI вернул ответ без текста: %s", result)
            return "AI-агент не вернул текст ответа."

        if result.get("id"):
            chat_memory[chat_id] = result["id"]

        logging.info("AI успешно вернул ответ")

        return answer

    except requests.RequestException:
        logging.exception("Ошибка обращения к AI API")

        return (
            "Не удалось связаться с AI-агентом. "
            "Проверьте настройки API."
        )

    except Exception:
        logging.exception("Неизвестная ошибка AI")

        return "Произошла внутренняя ошибка при анализе."

# =========================
# START
# =========================

@bot.message_handler(commands=["start"])
def start(message):

    bot.reply_to(
        message,
        "INVEST AI подключён!\n\n"
        "Я помогу анализировать российский рынок.\n\n"
        "Доступные команды:\n"
        "/portfolio — анализ портфеля\n"
        "/ozph — анализ Ozon Фармацевтика\n"
        "/ydex — анализ Яндекса\n"
        "/bonds — анализ облигаций\n"
        "/help — помощь\n"
        "/reset — сброс диалога"
    )

# =========================
# HELP
# =========================

@bot.message_handler(commands=["help"])
def help_command(message):

    bot.reply_to(
        message,
        "INVEST AI — инвестиционный помощник.\n\n"
        "Отправляй запросы по рынку, акциям, облигациям "
        "и своему портфелю."
    )

# =========================
# СБРОС ДИАЛОГА
# =========================

@bot.message_handler(commands=["reset"])
def reset(message):

    chat_memory.pop(message.chat.id, None)

    bot.reply_to(message, "Контекст диалога сброшен.")

# =========================
# КОМАНДЫ АНАЛИЗА
# =========================

@bot.message_handler(commands=["portfolio"])
def portfolio(message):
    process_ai_request(message, "Проанализируй мой инвестиционный портфель.")

@bot.message_handler(commands=["ozph"])
def ozph(message):
    process_ai_request(message, "Проведи актуальный анализ акций Ozon Фармацевтика (OZPH).")

@bot.message_handler(commands=["ydex"])
def ydex(message):
    process_ai_request(message, "Проведи актуальный анализ акций Яндекса (YDEX).")

@bot.message_handler(commands=["bonds"])
def bonds(message):
    process_ai_request(message, "Проанализируй российский рынок облигаций.")

# =========================
# ОБРАБОТКА AI ЗАПРОСОВ
# =========================

def process_ai_request(message, prompt=None):

    chat_id = message.chat.id

    try:
        bot.send_chat_action(chat_id, "typing")

        user_text = message.text or ""

        if prompt:
            user_text = prompt

        result = ask_ai(chat_id, user_text)

        for i in range(0, len(result), 4000):
            bot.send_message(
                chat_id,
                result[i:i + 4000]
            )

    except Exception:
        logging.exception("Ошибка обработки сообщения")

        bot.send_message(
            chat_id,
            "Не удалось обработать запрос. Попробуйте позже."
        )

# =========================
# ОБЫЧНЫЕ СООБЩЕНИЯ
# =========================

@bot.message_handler(func=lambda message: True)
def answer(message):

    process_ai_request(message)

# =========================
# HTTP HEALTH CHECK
# =========================

class HealthHandler(BaseHTTPRequestHandler):

    def do_GET(self):

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()

        self.wfile.write(b"INVEST AI is running")

    def log_message(self, format, *args):
        pass


def run_web():

    server = HTTPServer(("0.0.0.0", PORT), HealthHandler)

    logging.info("HTTP server started on port %s", PORT)

    server.serve_forever()

# =========================
# ЗАПУСК
# =========================

if __name__ == "__main__":

    threading.Thread(
        target=run_web,
        daemon=True
    ).start()

    logging.info("Удаляем старый Telegram webhook")

    bot.delete_webhook(drop_pending_updates=True)

    time.sleep(3)

    logging.info("INVEST AI запускается")

    bot.infinity_polling(
        skip_pending=True,
        timeout=30,
        long_polling_timeout=30
    )
# redeploy