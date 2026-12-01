import os
import threading
import logging
import requests
import telebot

from http.server import BaseHTTPRequestHandler, HTTPServer

# НАСТРОЙКИ
TOKEN = os.getenv("TELEGRAM_TOKEN")
AI_TOKEN = os.getenv("TIMEWEB_AI_TOKEN")
AGENT_ACCESS_ID = "8e75daba-3c59-4428-b68c-b2c83a8c33fe"
PORT = int(os.getenv("PORT", "8080"))

logging.basicConfig(level=logging.INFO)

if not TOKEN:
    raise RuntimeError("Не задан TELEGRAM_TOKEN")

if not AI_TOKEN:
    raise RuntimeError("Не задан TIMEWEB_AI_TOKEN")

bot = telebot.TeleBot(TOKEN)

# ПАМЯТЬ ДИАЛОГОВ
chat_memory = {}

# ЗАПРОС К AI-АГЕНТУ TIMEWEB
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
        response = requests.post(
            url,
            headers=headers,
            json=data,
            timeout=120
        )

        response.raise_for_status()
        result = response.json()

        answer = result.get("message")
        if not answer:
            logging.error("Timeweb вернул ответ без текста: %s", result)
            return "Агент не вернул текст ответа. Попробуй ещё раз."

        if result.get("id"):
            chat_memory[chat_id] = result["id"]

        return answer

    except requests.RequestException as error:
        logging.exception("Ошибка обращения к AI")
        return "Не удалось связаться с AI-агентом. Попробуй позже."

# START
@bot.message_handler(commands=["start"])
def start(message):
    bot.reply_to(
        message,
        "INVEST AI подключён!\n\n"
        "Теперь я могу передавать твои запросы AI-агенту.\n\n"
        "Напиши, что хочешь проанализировать:\n"
        "акции, облигации, портфель или рынок."
    )

# HELP
@bot.message_handler(commands=["help"])
def help_command(message):
    bot.reply_to(
        message,
        "INVEST AI — инвестиционный помощник.\n"
        "Отправляй любой текстовый запрос для анализа.\n"
        "/reset — начать новый диалог."
    )

# СБРОС ПАМЯТИ
@bot.message_handler(commands=["reset"])
def reset(message):
    chat_memory.pop(message.chat.id, None)
    bot.reply_to(message, "Контекст диалога сброшен.")

# ВСЕ ОСТАЛЬНЫЕ СООБЩЕНИЯ
@bot.message_handler(func=lambda message: True)
def answer(message):
    chat_id = message.chat.id

    bot.send_chat_action(chat_id, "typing")

    result = ask_ai(chat_id, message.text or "")

    # Telegram ограничивает длину одного сообщения
    for i in range(0, len(result), 4000):
        bot.send_message(chat_id, result[i:i + 4000])

# HTTP-СЕРВЕР TIMEWEB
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
    server.serve_forever()

threading.Thread(target=run_web, daemon=True).start()

# УДАЛЕНИЕ WEBHOOK
bot.delete_webhook(drop_pending_updates=True)

# ЗАПУСК
print("INVEST AI запускается...", flush=True)

bot.infinity_polling(
    skip_pending=True,
    timeout=30,
    long_polling_timeout=30
)
