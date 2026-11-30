import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import telebot

# Настройки
TOKEN = os.getenv("TELEGRAM_TOKEN")
PORT = int(os.getenv("PORT", "8080"))

if not TOKEN:
    raise RuntimeError("Не задан TELEGRAM_TOKEN в Timeweb")

# Создание бота
bot = telebot.TeleBot(TOKEN)

# Команда START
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

# Команда HELP
@bot.message_handler(commands=["help"])
def help_command(message):
    bot.reply_to(
        message,
        "INVEST AI готов к работе!\n"
        "Напиши /start для начала."
    )

# Остальные сообщения
@bot.message_handler(func=lambda message: True)
def answer(message):
    bot.reply_to(
        message,
        "Принял запрос. INVEST AI готов к дальнейшей работе."
    )

# HTTP-сервер для проверки Timeweb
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
    print(f"HTTP server started on port {PORT}", flush=True)
    server.serve_forever()

# Запуск HTTP-сервера
threading.Thread(
    target=run_web,
    daemon=True
).start()

# Удаление старого Webhook
print("Удаляем старый Webhook...", flush=True)
bot.delete_webhook(drop_pending_updates=True)
print("Webhook удалён успешно", flush=True)

# Запуск Telegram
print("INVEST AI запускается...", flush=True)
bot.infinity_polling(
    skip_pending=True,
    timeout=30,
    long_polling_timeout=30
)
