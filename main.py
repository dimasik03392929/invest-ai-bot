import os
import telebot

TOKEN = os.getenv("TELEGRAM_TOKEN")
bot = telebot.TeleBot(TOKEN)

@bot.message_handler(commands=['start'])
def start(message):
    bot.reply_to(
        message,
        "INVEST AI запущен!\n\n"
        "Я помогу анализировать российский рынок\n"
        "Доступные команды:\n"
        "/portfolio — анализ портфеля\n"
        "/ozph — анализ Ozon Фармацевтика\n"
        "/ydex — анализ Яндекса\n"
        "/bonds — анализ облигаций\n"
        "/help — помощь"
    )

@bot.message_handler(commands=['help'])
def help(message):
    bot.reply_to(message, "Напиши /start для начала работы")

@bot.message_handler(func=lambda message: True)
def answer(message):
    bot.reply_to(
        message,
        "Принял запрос. INVEST AI готов к дальнейшей работе"
    )

bot.infinity_polling()
