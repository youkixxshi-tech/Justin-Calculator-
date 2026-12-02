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

# သင်္ချာတွက်ချက်မှု ပုံစံဟုတ်/မဟုတ် စစ်သည့် pattern (+, -, *, /, ×, ÷, x, ဂဏန်း၊ ကွင်းစ/ကွင်းပိတ်)
MATH_EXPR_RE = re.compile(r"^[\s0-9.,+\-*/×÷xX()]+$")


def safe_calc(expr: str) -> float | int:
    cleaned = expr.strip()
    if not cleaned or not MATH_EXPR_RE.match(cleaned):
        raise ValueError("Not a math expression")

    # ဂဏန်းနဲ့ operator အနည်းဆုံး တစ်ခုစီ ပါရမည်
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
        if isinstance(n
