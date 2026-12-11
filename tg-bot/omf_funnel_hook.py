"""OmniMindFlow welcome funnel, hosted inside this (single) poller of the shared bot.

Why here: a Telegram bot token can have only ONE getUpdates consumer. This bot is that
consumer, so the funnel (menu of profiles -> free-trial offer -> delayed subscription
offer) runs as extra handlers instead of a second poller (which would 409 both).

It only claims what is clearly funnel traffic and leaves everything else to the
existing handlers:
  * /start with a funnel payload (ch | desc | pin) — the channel CTA / pinned post / About link;
  * callback buttons "profile:<id>".
A plain /start (and ref codes, menus, inline hand-offs) still goes to cmd_start.

Fail-soft: if the OmniMindFlow copy of welcome_funnel.py cannot be loaded, install()
logs a warning and the bot runs exactly as before.
"""
from __future__ import annotations

import importlib.util
import json
import logging
import os
import sys
import time
import types

from telegram import InlineKeyboardMarkup
from telegram.ext import (
    ApplicationHandlerStop, CallbackQueryHandler, ContextTypes, MessageHandler, filters,
)

log = logging.getLogger("omf_funnel")

HERE = os.path.dirname(os.path.abspath(__file__))
FUNNEL_PY = os.environ.get("OMF_FUNNEL_PY") or os.path.normpath(os.path.join(
    HERE, "..", "..", "OmniMindFlow", "backend", "app", "services", "welcome_funnel.py"))
STATE = os.path.join(HERE, "omf_funnel_state.json")
SOURCES = ("ch", "desc", "pin")
SUB_AFTER_HOURS = float(os.environ.get("OMF_FUNNEL_SUB_AFTER_HOURS", "48") or 48)


def _load(username: str):
    """Import welcome_funnel.py by path with a stub `app.config`, so it never reads
    another project's settings or .env."""
    saved = {k: sys.modules.get(k) for k in ("app", "app.config")}
    app_pkg = types.ModuleType("app")
    app_pkg.__path__ = []  # type: ignore[attr-defined]
    cfg = types.ModuleType("app.config")
    cfg.settings = types.SimpleNamespace(  # type: ignore[attr-defined]
        telegram_bot_username=username,
        platform_url=os.environ.get("OMF_PLATFORM_URL", "https://omnimind.agc-flow.online"))
    sys.modules["app"], sys.modules["app.config"] = app_pkg, cfg
    try:
        spec = importlib.util.spec_from_file_location("omf_welcome_funnel", FUNNEL_PY)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        return mod
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def _state() -> dict:
    try:
        with open(STATE, encoding="utf-8") as f:
            st = json.load(f)
        return st if isinstance(st.get("users"), dict) else {"users": {}}
    except (OSError, ValueError):
        return {"users": {}}


def _save(st: dict) -> None:
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(tmp, STATE)


async def _send(bot, chat_id: int, actions: list[dict]) -> None:
    for a in actions:
        kb = InlineKeyboardMarkup.from_dict(a["reply_markup"]) if a.get("reply_markup") else None
        await bot.send_message(chat_id=chat_id, text=a["text"], parse_mode="HTML", reply_markup=kb)


def install(app, username: str) -> bool:
    """Attach the funnel handlers to the Application. Returns True when active."""
    try:
        fn = _load(username)
    except Exception as exc:  # noqa: BLE001 — never take the main bot down
        log.warning("OMF funnel disabled (cannot load %s): %s", FUNNEL_PY, exc)
        return False

    async def on_start(update, context: ContextTypes.DEFAULT_TYPE):
        msg = update.effective_message
        if not msg or update.effective_chat.type != "private":
            return
        decided = fn.reply_for_update({"message": {
            "text": msg.text, "chat": {"id": update.effective_chat.id, "type": "private"},
            "from": {"first_name": update.effective_user.first_name}}})
        if not decided:
            return
        st = _state()
        st["users"].setdefault(str(decided["chat_id"]), {}).setdefault("started_at", time.time())
        _save(st)
        await _send(context.bot, decided["chat_id"], decided["actions"])
        raise ApplicationHandlerStop

    async def on_profile(update, context: ContextTypes.DEFAULT_TYPE):
        q = update.callback_query
        chat = q.message.chat if q and q.message else None
        if not chat or chat.type != "private":
            return
        decided = fn.reply_for_update({"callback_query": {
            "id": q.id, "data": q.data, "message": {"chat": {"id": chat.id, "type": "private"}}}})
        if not decided:
            return
        await q.answer()
        st = _state()
        u = st["users"].setdefault(str(chat.id), {})
        u["profile"], u["profile_at"] = decided.get("profile"), time.time()
        _save(st)
        await _send(context.bot, chat.id, decided["actions"])
        raise ApplicationHandlerStop

    async def offers(context: ContextTypes.DEFAULT_TYPE):
        st = _state()
        for cid, prof in fn.due_subscription_offers(st["users"], time.time(), SUB_AFTER_HOURS):
            try:
                await _send(context.bot, cid, fn.subscription_actions(prof))
            except Exception as exc:  # noqa: BLE001 — blocked bot etc.: mark done, don't retry forever
                log.warning("subscription offer to %s failed: %s", cid, exc)
            st["users"][str(cid)]["sub_offered"] = True
            _save(st)

    pattern = r"^/start(?:@\w+)?\s+(?:%s)\b" % "|".join(SOURCES)
    app.add_handler(MessageHandler(filters.Regex(pattern) & filters.ChatType.PRIVATE, on_start), group=-1)
    app.add_handler(CallbackQueryHandler(on_profile, pattern=r"^profile:"), group=-1)
    if app.job_queue:
        app.job_queue.run_repeating(offers, interval=600, first=60)
    log.info("OMF funnel active (sources=%s, sub after %sh)", ",".join(SOURCES), SUB_AFTER_HOURS)
    return True
