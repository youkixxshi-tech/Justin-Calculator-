import ast
import asyncio
import operator
import os
import re
import threading
import time
import urllib.request
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

BOT_TOKEN = os.getenv("BOT_TOKEN", "9054794574:AAH70JZ7aMX6KNidDXa8XAyiesyECO9-FmQ")
PORT = int(os.getenv("PORT", "10000"))
APP_URL = (os.getenv("APP_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")

ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def safe_calc(expr: str) -> float | int:
    normalized = (
        expr.replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace(",", "")
    )
    normalized = re.sub(r"(?<![a-zA-Z0-9_])[xX](?![a-zA-Z0-9_])", "*", normalized)

    node = ast.parse(normalized.strip(), mode="eval")

    def _eval(n):
        if isinstance(n, ast.Expression):
            return _eval(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in ALLOWED_OPERATORS:
            left = _eval(n.left)
            right = _eval(n.right)
            if isinstance(n.op, ast.Div) and right == 0:
                raise ZeroDivisionError("0 နဲ့ စားလို့မရပါ")
            return ALLOWED_OPERATORS[type(n.op)](left, right)
        if isinstance(n, ast.UnaryOp) and type(n.op) in ALLOWED_OPERATORS:
            return ALLOWED_OPERATORS[type(n.op)](_eval(n.operand))
        raise ValueError("Invalid math expression")

    result = _eval(node)
    if isinstance(result, float) and result.is_integer():
        return int(result)
    return round(result, 6) if isinstance(result, float) else result


# --- Keep-Alive Web Server + Self-Ping ---
web_app = Flask(__name__)


@web_app.route("/")
@web_app.route("/health")
def home():
    return "Calculator Bot is alive", 200


def run_web_server():
    web_app.run(host="0.0.0.0", port=PORT)


def self_ping_loop(interval_seconds: int = 600):
    if not APP_URL:
        print("APP_URL / RENDER_EXTERNAL_URL not set; relying on external Uptime monitor.")
        return

    ping_url = f"{APP_URL}/health"
    time.sleep(20)
    while True:
        try:
            with urllib.request.urlopen(ping_url, timeout=15) as resp:
                print(f"Self-ping {ping_url} -> {resp.status}")
        except Exception as e:
            print(f"Self-ping failed: {e}")
        time.sleep(interval_seconds)


# --- Telegram Bot Commands ---
async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🧮 Calculator Bot Ready!\n"
        "တွက်ချင်ရင် `/calc 500*3+200` လို့ ရိုက်ပါ။",
        parse_mode="Markdown",
    )


async def calc_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return

    expr = " ".join(context.args).strip() if context.args else ""
    if not expr:
        await update.message.reply_text(
            "အသုံးပြုပုံ: `/calc 1500*2+500`",
            parse_mode="Markdown",
        )
        return

    try:
        ans = safe_calc(expr)
        await update.message.reply_text(
            f"🧮 `{expr}` = **{ans:,}**",
            parse_mode="Markdown",
        )
    except ZeroDivisionError:
        await update.message.reply_text("❌ 0 နဲ့ စားလို့မရပါဘူး။")
    except Exception:
        await update.message.reply_text(
            "❌ တွက်လို့မရတဲ့ ပုံစံဖြစ်နေပါတယ်။ ဥပမာ - `/calc 100+250*2`",
            parse_mode="Markdown",
        )


def main():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    threading.Thread(target=run_web_server, daemon=True).start()
    threading.Thread(target=self_ping_loop, daemon=True).start()

    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("calc", calc_cmd))

    print("Calculator Bot (24/7 Keep-Alive) running...")
    app.run_polling()


if __name__ == "__main__":
    main()
