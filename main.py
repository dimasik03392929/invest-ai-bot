
import os
import time
import logging
import threading
import requests
import telebot

from datetime import datetime
from zoneinfo import ZoneInfo
from http.server import BaseHTTPRequestHandler, HTTPServer

# =========================
# НАСТРОЙКИ
# =========================

TOKEN = os.getenv("TELEGRAM_TOKEN")
AI_TOKEN = os.getenv("TIMEWEB_AI_TOKEN")

AGENT_ACCESS_ID = "8e75daba-3c59-4428-b68c-b2c83a8c33fe"

PORT = int(os.getenv("PORT", "8080"))

MOEX_URL = "https://iss.moex.com/iss"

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
# ПОЛУЧЕНИЕ КОТИРОВОК MOEX
# =========================

def get_moex_quote(ticker):

    url = (
        f"{MOEX_URL}/engines/stock/markets/shares/"
        f"boards/TQBR/securities/{ticker}.json"
    )

    params = {
        "iss.meta": "off",
        "iss.only": "marketdata,securities"
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=(10, 20)
        )

        response.raise_for_status()

        result = response.json()

        marketdata = result.get("marketdata", {})
        columns = marketdata.get("columns", [])
        rows = marketdata.get("data", [])

        if not rows:
            return {
                "ticker": ticker,
                "status": "NO_DATA",
                "message": "MOEX не вернула рыночные данные."
            }

        row = dict(zip(columns, rows[0]))

        # Только фактически возвращённые торговые цены.
        price = None

        for field in ("LAST", "LCURRENTPRICE", "MARKETPRICE"):
            value = row.get(field)

            if value is not None:
                try:
                    price = float(value)
                    break
                except (ValueError, TypeError):
                    pass

        if price is None:
            return {
                "ticker": ticker,
                "status": "NO_TRADE_PRICE",
                "message": "Цена последней сделки недоступна.",
                "exchange_time": row.get("TIME"),
                "system_time": row.get("SYSTIME")
            }

        return {
            "ticker": ticker,
            "status": "OK",
            "price": price,
            "currency": "RUB",
            "board": row.get("BOARDID"),
            "trade_time": row.get("TIME"),
            "exchange_system_time": row.get("SYSTIME"),
            "previous_price": row.get("PREVPRICE"),
            "source": "MOEX ISS",
            "delay": "Ориентировочно 15 минут"
        }

    except requests.RequestException as error:

        logging.exception("Ошибка MOEX: %s", ticker)

        return {
            "ticker": ticker,
            "status": "ERROR",
            "message": str(error)
        }

    except Exception:

        logging.exception("Ошибка обработки котировки")

        return {
            "ticker": ticker,
            "status": "ERROR",
            "message": "Ошибка обработки ответа MOEX."
        }


# =========================
# ФОРМИРОВАНИЕ РЫНОЧНЫХ ДАННЫХ
# =========================

def get_market_snapshot(tickers):

    timestamp = datetime.now(
        ZoneInfo("Europe/Moscow")
    ).strftime("%d.%m.%Y %H:%M:%S")

    quotes = []

    for ticker in tickers:

        quote = get_moex_quote(ticker)

        quotes.append(quote)

        logging.info(
            "MOEX %s: %s",
            ticker,
            quote.get("status")
        )

    return {
        "source": "MOEX ISS",
        "received_at_moscow": timestamp,
        "quotes": quotes
    }


def format_market_snapshot(snapshot):

    lines = [
        "РЫНОЧНЫЕ ДАННЫЕ",
        "Источник: MOEX ISS",
        "Время получения: "
        + snapshot["received_at_moscow"],
        "Бесплатные данные могут иметь задержку около 15 минут.",
        ""
    ]

    for quote in snapshot["quotes"]:

        ticker = quote["ticker"]

        if quote["status"] == "OK":

            lines.append(
                f"{ticker}: {quote['price']:.2f} RUB"
            )

            lines.append(
                f"Время сделки: {quote.get('trade_time')}"
            )

            lines.append(
                f"Время системы MOEX: "
                f"{quote.get('exchange_system_time')}"
            )

            lines.append(
                f"Предыдущая цена: "
                f"{quote.get('previous_price')}"
            )

            lines.append(
                f"Режим торгов: {quote.get('board')}"
            )

        else:

            lines.append(
                f"{ticker}: данные недоступны"
            )

            lines.append(
                str(quote.get("message", ""))
            )

        lines.append("")

    return "\n".join(lines)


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

        logging.info(
            "Отправляем запрос AI. Chat ID: %s",
            chat_id
        )

        response = requests.post(
            url,
            headers=headers,
            json=data,
            timeout=(15, 120)
        )

        logging.info(
            "AI API HTTP status: %s",
            response.status_code
        )

        response.raise_for_status()

        result = response.json()

        answer = result.get("message")

        if not answer:

            logging.error(
                "AI вернул ответ без текста: %s",
                result
            )

            return "AI-агент не вернул текст ответа."

        if result.get("id"):
            chat_memory[chat_id] = result["id"]

        logging.info("AI успешно вернул ответ")

        return answer

    except requests.RequestException:

        logging.exception("Ошибка обращения к AI API")

        return (
            "Не удалось связаться с AI-агентом. "
            "Проверьте баланс и доступность API."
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
        "Доступные команды:\n"
        "/portfolio — анализ портфеля\n"
        "/ozph — анализ Ozon Фармацевтика\n"
        "/ydex — анализ Яндекса\n"
        "/bonds — анализ облигаций\n"
        "/quotes — проверка котировок MOEX\n"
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
        "Доступны акции, облигации и анализ портфеля.\n"
        "Котировки акций получаются через MOEX ISS."
    )


# =========================
# СБРОС ДИАЛОГА
# =========================

@bot.message_handler(commands=["reset"])
def reset(message):

    chat_memory.pop(message.chat.id, None)

    bot.reply_to(
        message,
        "Контекст диалога сброшен."
    )


# =========================
# ОБЩАЯ ОБРАБОТКА ЗАПРОСОВ
# =========================

def process_ai_request(message, prompt=None, tickers=None):

    chat_id = message.chat.id

    try:

        bot.send_chat_action(chat_id, "typing")

        user_text = prompt or message.text or ""

        if tickers:

            snapshot = get_market_snapshot(tickers)

            market_text = format_market_snapshot(snapshot)

            user_text += (
                "\n\n"
                + market_text
                + "\n\n"
                "ИНСТРУКЦИЯ ПО ДАННЫМ:\n"
                "Используй переданные котировки как отдельный "
                "снимок рынка. Не называй их онлайн-котировками. "
                "Указывай источник и время получения. "
                "Не выдумывай отсутствующие цены. "
                "Если цена недоступна, прямо сообщи об этом. "
                "Не смешивай цену последней сделки с предыдущей "
                "ценой закрытия. "
                "Для расчёта доходности используй среднюю цену "
                "покупки только если она известна."
            )

        result = ask_ai(chat_id, user_text)

        for i in range(0, len(result), 4000):

            bot.send_message(
                chat_id,
                result[i:i + 4000]
            )

    except Exception:

        logging.exception(
            "Ошибка обработки сообщения"
        )

        bot.send_message(
            chat_id,
            "Не удалось обработать запрос. Попробуйте позже."
        )


# =========================
# КОМАНДЫ АНАЛИЗА
# =========================

@bot.message_handler(commands=["portfolio"])
def portfolio(message):

    process_ai_request(
        message,
        "Проанализируй мой инвестиционный портфель. "
        "Используй переданные котировки OZPH и YDEX. "
        "Не придумывай цены облигаций и фонда, "
        "если их точные тикеры неизвестны.",
        ["OZPH", "YDEX"]
    )


@bot.message_handler(commands=["ozph"])
def ozph(message):

    process_ai_request(
        message,
        "Проведи анализ Ozon Фармацевтика (OZPH). "
        "Оцени текущую цену, динамику, риски, "
        "возможные уровни покупки и продажи.",
        ["OZPH"]
    )


@bot.message_handler(commands=["ydex"])
def ydex(message):

    process_ai_request(
        message,
        "Проведи анализ Яндекса (YDEX). "
        "Оцени текущую цену, динамику, риски, "
        "возможные уровни покупки и продажи.",
        ["YDEX"]
    )


@bot.message_handler(commands=["bonds"])
def bonds(message):

    process_ai_request(
        message,
        "Проанализируй российский рынок облигаций. "
        "Не выдумывай текущие котировки, доходность "
        "и параметры выпусков. Укажи, какие ISIN "
        "или тикеры нужны для точного анализа."
    )


# =========================
# ПРОВЕРКА MOEX
# =========================

@bot.message_handler(commands=["quotes"])
def quotes(message):

    snapshot = get_market_snapshot(
        ["OZPH", "YDEX"]
    )

    result = format_market_snapshot(snapshot)

    bot.send_message(
        message.chat.id,
        result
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

        self.send_header(
            "Content-Type",
            "text/plain"
        )

        self.end_headers()

        self.wfile.write(
            b"INVEST AI is running"
        )

    def log_message(self, format, *args):
        pass


def run_web():

    server = HTTPServer(
        ("0.0.0.0", PORT),
        HealthHandler
    )

    logging.info(
        "HTTP server started on port %s",
        PORT
    )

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

    bot.delete_webhook(
        drop_pending_updates=True
    )

    time.sleep(3)

    logging.info("INVEST AI запускается")

    bot.infinity_polling(
        skip_pending=True,
        timeout=30,
        long_polling_timeout=30
    )
