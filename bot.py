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
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

BOT_TOKEN = os.getenv("BOT_TOKEN", "9054794574:time")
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

MATH_EXPR_RE = re.compile(r"^[\s0-9.,+\-*/×÷xX()]+$")


def safe_calc(expr: str) -> float | int:
    cleaned = expr.strip()
    if not cleaned or not MATH_EXPR_RE.match(cleaned):
        raise ValueError("Not a math expression")

    if not re.search(r"\d", cleaned) or not re.search(r"[+\-*/×÷xX]", cleaned):
        raise ValueError("Not a math expression")

    normalized = (
        cleaned.replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace(",", "")
    )
    normalized = re.sub(r"(?<![a-zA-Z0-9_])[xX](?![a-zA-Z0-9_])", "*", normalized)

    node = ast.parse(normalized, mode="eval")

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


# --- Telegram Bot Handlers ---
async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🧮 Calculator Bot Ready!\n"
        "တွက်ချင်တဲ့ ဂဏန်းကို တန်းရိုက်လိုက်ပါ (ဥပမာ - `500*3+200`)။",
        parse_mode="Markdown",
    )


async def handle_calc_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    expr = update.message.text.strip()
    if not MATH_EXPR_RE.match(expr):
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
        return


def main():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    threading.Thread(target=run_web_server, daemon=True).start()
    threading.Thread(target=self_ping_loop, daemon=True).start()

    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_calc_text))

    print("Calculator Bot (No /calc command, 24/7 Keep-Alive) running...")
    app.run_polling()


if __name__ == "__main__":
    main()
