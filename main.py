import os
import threading
import logging
import requests
import telebot

from http.server import BaseHTTPRequestHandler, HTTPServer

# -------------------------
# НАСТРОЙКИ
# -------------------------

TOKEN = os.getenv("TELEGRAM_TOKEN")
PORT = int(os.getenv("PORT", "8080"))

logging.basicConfig(level=logging.INFO)

if not TOKEN:
    raise RuntimeError(
        "Не задан TELEGRAM_TOKEN в переменных окружения Timeweb"
    )

# -------------------------
# ПРОВЕРКА TELEGRAM TOKEN
# -------------------------

print("Проверяем Telegram-токен...", flush=True)

try:
    response = requests.get(
        f"https://api.telegram.org/bot{TOKEN}/getMe",
        timeout=20
    )

    print(
        f"Результат проверки токена: HTTP {response.status_code}",
        flush=True
    )

    data = response.json()

    if not data.get("ok"):
        print(
            "Telegram отклонил токен: "
            + str(data.get("description", "Неизвестная ошибка")),
            flush=True
        )
        raise RuntimeError("Telegram не принял токен")

    print(
        "Токен принят. Бот: "
        + data["result"]["username"],
        flush=True
    )

except requests.RequestException as error:
    print("Ошибка соединения с Telegram: " + str(error), flush=True)
    raise

# -------------------------
# СОЗДАНИЕ БОТА
# -------------------------

bot = telebot.TeleBot(TOKEN)

# -------------------------
# КОМАНДА START
# -------------------------

@bot.message_handler(commands=["start"])
def start(message):
    bot.reply_to(
        message,
        "INVEST AI запущен!\n\n"
        "Я помогу анализировать российский рынок.\n\n"
        "Доступные команды:\n"
        "/portfolio — анализ портфеля\n"
        "/ozph — анализ Ozon Фармацевтики\n"
        "/ydex — анализ Яндекса\n"
        "/bonds — анализ облигаций\n"
        "/help — помощь"
    )

# -------------------------
# КОМАНДА HELP
# -------------------------

@bot.message_handler(commands=["help"])
def help_command(message):
    bot.reply_to(
        message,
        "INVEST AI готов к работе!\n"
        "Напиши /start для начала."
    )

# -------------------------
# ОСТАЛЬНЫЕ СООБЩЕНИЯ
# -------------------------

@bot.message_handler(func=lambda message: True)
def answer(message):
    bot.reply_to(
        message,
        "Принял запрос. INVEST AI готов к дальнейшей работе."
    )

# -------------------------
# HTTP-СЕРВЕР TIMEWEB
# -------------------------

class HealthHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"INVEST AI is running")

    def log_message(self, format, *args):
        pass


def run_web():
    try:
        server = HTTPServer(("0.0.0.0", PORT), HealthHandler)
        print(
            f"HTTP-сервер запущен на порту {PORT}",
            flush=True
        )
        server.serve_forever()

    except Exception as error:
        print("Ошибка HTTP-сервера: " + str(error), flush=True)


threading.Thread(
    target=run_web,
    daemon=True
).start()

# -------------------------
# УДАЛЕНИЕ WEBHOOK
# -------------------------

print("Проверяем и удаляем старый Webhook...", flush=True)

try:
    bot.delete_webhook(drop_pending_updates=True)
    print("Webhook удалён успешно", flush=True)

except Exception as error:
    print("Ошибка удаления Webhook: " + str(error), flush=True)
    raise

# -------------------------
# ЗАПУСК TELEGRAM
# -------------------------

print("INVEST AI запускается...", flush=True)

bot.infinity_polling(
    skip_pending=True,
    timeout=30,
    long_polling_timeout=30
)
