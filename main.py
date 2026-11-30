import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import telebot

TOKEN = os.getenv("TELEGRAM_TOKEN")
PORT = int(os.getenv("PORT", "8080"))

if not TOKEN:
    raise RuntimeError("Не задан TELEGRAM_TOKEN в настройках Timeweb")

bot = telebot.TeleBot(TOKEN)

@bot.message_handler(commands=["start"])
def start(message):
    bot.reply_to(
        message,
        "INVEST AI запущен!\n\n"
        "Доступные команды:\n"
        "/portfolio — анализ портфеля\n"
        "/ozph — анализ Ozon Фармацевтики\n"
        "/ydex — анализ Яндекса\n"
        "/bonds — анализ облигаций\n"
        "/help — помощь"
    )

@bot.message_handler(commands=["help"])
def help_command(message):
    bot.reply_to(message, "Напиши /start для начала работы")

@bot.message_handler(func=lambda message: True)
def answer(message):
    bot.reply_to(message, "Принял запрос. INVEST AI готов к дальнейшей работе.")

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"INVEST AI is running")

    def log_message(self, format, *args):
        pass

def run_web():
    server = HTTPServer(("0.0.0.0", PORT), HealthHandler)
    server.serve_forever()

threading.Thread(target=run_web, daemon=True).start()

print(f"INVEST AI started on port {PORT}", flush=True)
bot.delete_webhook(drop_pending_updates=True)
print("Webhook удалён успешно", flush=True)
bot.infinity_polling(skip_pending=True)


