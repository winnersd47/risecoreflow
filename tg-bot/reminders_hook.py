"""Daily operator digest + personal reminders, hosted inside the single poller.

Only the owner (ADMIN_IDS) can use it, and everything goes to their own private chat —
no channel posts, no mass messages.

  * Every day at REMINDER_HOUR (local PC time, default 10) the bot DMs a short digest:
    channel members (with the change since yesterday), what was published in the last
    24 h and its views, how many drafts wait, and ONE concrete task for today.
    Buttons: "Сделал" / "Завтра" (the answer is stored; a streak is shown next day).
  * /remind <when> <text>   when = "через 2ч" | "через 30м" | "завтра 10:00" |
                              "сегодня 20:00" | "15.12 18:30" | "18:30"
  * /reminders              list pending
  * /unremind <n>           delete one

Digest sources are local files only (OmniMindFlow published.jsonl / views.jsonl / dev DB)
plus one getChatMemberCount call per channel. A missing source is skipped, never fatal.
Fail-soft: if anything breaks in install(), the bot runs exactly as before.
"""
from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes

log = logging.getLogger("reminders")

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "reminders_state.json")
OMF_BACKEND = os.environ.get("OMF_BACKEND_DIR") or os.path.normpath(
    os.path.join(HERE, "..", "..", "OmniMindFlow", "backend"))
HOUR = int(os.environ.get("REMINDER_HOUR", "10") or 10)
MAX_PENDING = 100

# One concrete action per weekday (Mon=0). Things only the owner's hands can do —
# the pipeline already posts and measures on its own.
TASKS = [
    "Сделать один клип: взять промпт в «Видео-студии», сгенерировать ассет у себя в аккаунте и прогнать через «Клип из ассета».",
    "Позвать читателей: написать 5 знакомым из нужных профессий и дать ссылку на канал. Просмотры растут только с притоком людей.",
    "Проверить 5 черновиков в очереди и поставить в очередь те, что не стыдно показать.",
    "Ответить на всё, что пришло боту и в комментариях за вчера.",
    "Сделать один клип из серии про Боян и Трояна (кадр по сценарию «Выбор»).",
    "Оставить 1–2 полезных ответа в профильных чатах без рекламы, с ссылкой только по просьбе.",
    "Подвести неделю: что из опубликованного собрало больше просмотров и почему. Выбрать формат на следующую.",
]


# ── state ─────────────────────────────────────────────────────────────────────
def _load() -> dict:
    try:
        with open(STATE, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(st: dict) -> None:
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE)


def _owner(admin_ids) -> int | None:
    return min(admin_ids) if admin_ids else None


def _is_owner(update, admin_ids) -> bool:
    u = update.effective_user
    return bool(u and u.id in admin_ids and update.effective_chat and update.effective_chat.type == "private")


# ── time parsing ──────────────────────────────────────────────────────────────
_UNITS = {"м": 1, "мин": 1, "минут": 1, "минуту": 1, "минуты": 1,
          "ч": 60, "час": 60, "часа": 60, "часов": 60,
          "д": 1440, "дн": 1440, "день": 1440, "дня": 1440, "дней": 1440}
_REL = re.compile(r"^через\s+(\d{1,4})\s*([а-я]+)\s+(.+)$", re.I | re.S)
_DAYWORD = re.compile(r"^(сегодня|завтра|послезавтра)\s+(\d{1,2})[:.](\d{2})\s+(.+)$", re.I | re.S)
_DATE = re.compile(r"^(\d{1,2})\.(\d{1,2})(?:\.(\d{4}))?\s+(\d{1,2})[:.](\d{2})\s+(.+)$", re.S)
_TIME = re.compile(r"^(\d{1,2})[:.](\d{2})\s+(.+)$", re.S)


def parse_when(text: str, now: datetime) -> tuple[datetime, str] | None:
    """Return (due local-naive datetime, message) or None if the text is not understood."""
    text = text.strip()
    m = _REL.match(text)
    if m:
        unit = _UNITS.get(m.group(2).lower())
        if unit:
            return now + timedelta(minutes=int(m.group(1)) * unit), m.group(3).strip()
        return None
    m = _DAYWORD.match(text)
    if m:
        h, mi = int(m.group(2)), int(m.group(3))
        if h > 23 or mi > 59:
            return None
        add = {"сегодня": 0, "завтра": 1, "послезавтра": 2}[m.group(1).lower()]
        return (now + timedelta(days=add)).replace(hour=h, minute=mi, second=0, microsecond=0), m.group(4).strip()
    m = _DATE.match(text)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3) or now.year)
        h, mi = int(m.group(4)), int(m.group(5))
        try:
            due = datetime(y, mo, d, h, mi)
        except ValueError:
            return None
        if not m.group(3) and due < now:
            due = due.replace(year=y + 1)
        return due, m.group(6).strip()
    m = _TIME.match(text)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        if h > 23 or mi > 59:
            return None
        due = now.replace(hour=h, minute=mi, second=0, microsecond=0)
        if due <= now:
            due += timedelta(days=1)
        return due, m.group(3).strip()
    return None


# ── digest data ───────────────────────────────────────────────────────────────
def _env_value(key: str) -> str:
    if os.environ.get(key):
        return os.environ[key]
    try:
        with open(os.path.join(OMF_BACKEND, ".env"), encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith(key + "=") and not line.startswith("#"):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def _jsonl(path: str) -> list[dict]:
    rows: list[dict] = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return rows


def _posts_24h() -> tuple[int, int, int]:
    """(posts in last 24h, views on those, rows with a views reading)."""
    cut = datetime.now(timezone.utc) - timedelta(hours=24)
    views = {str(r.get("message_id")): r.get("views", 0) for r in _jsonl(os.path.join(OMF_BACKEND, "scripts", "views.jsonl"))}
    n = v = known = 0
    for r in _jsonl(os.path.join(OMF_BACKEND, "scripts", "published.jsonl")):
        try:
            ts = datetime.fromisoformat(str(r.get("published_at")))
        except ValueError:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if ts >= cut:
            n += 1
            mid = str(r.get("message_id"))
            if mid in views:
                v += int(views[mid] or 0)
                known += 1
    return n, v, known


def _drafts() -> tuple[int, int] | None:
    for name in ("aios_dev.db",):
        path = os.path.join(OMF_BACKEND, name)
        if os.path.exists(path):
            try:
                con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=3)
                try:
                    rows = dict(con.execute("select status, count(*) from content_posts group by 1").fetchall())
                finally:
                    con.close()
                return int(rows.get("draft", 0)), int(rows.get("queued", 0))
            except sqlite3.Error:
                return None
    return None


async def _members(bot) -> dict[str, int]:
    out: dict[str, int] = {}
    for label, key in (("основной", "TELEGRAM_CHANNEL_MAIN"), ("второй", "TELEGRAM_CHANNEL_SECONDARY")):
        cid = _env_value(key)
        if not cid:
            continue
        try:
            out[label] = int(await bot.get_chat_member_count(cid))
        except Exception as e:  # noqa: BLE001 — telegram flakiness must not kill the digest
            log.warning("member count %s failed: %s", label, type(e).__name__)
    return out


async def build_digest(bot, st: dict, today: datetime) -> tuple[str, InlineKeyboardMarkup]:
    lines = [f"<b>Утро, {today:%d.%m}</b>"]
    mem = await _members(bot)
    if mem:
        prev = st.get("members", {})
        parts = []
        for k, v in mem.items():
            d = v - int(prev.get(k, v))
            parts.append(f"{k} {v}" + (f" ({d:+d})" if d else ""))
        lines.append("Подписчики: " + ", ".join(parts))
        st["members"] = mem
    n, v, known = _posts_24h()
    lines.append(f"За сутки опубликовано: {n}" + (f", просмотров {v}" if known else ""))
    dr = _drafts()
    if dr:
        lines.append(f"Черновиков ждёт: {dr[0]}, в очереди: {dr[1]}")
    streak = st.get("streak", 0)
    if streak:
        lines.append(f"Серия «сделал» подряд: {streak}")
    lines.append("")
    lines.append("<b>Сегодня руками:</b> " + TASKS[today.weekday() % len(TASKS)])
    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Сделал", callback_data="rem:done"),
        InlineKeyboardButton("⏰ Завтра", callback_data="rem:skip"),
    ]])
    return "\n".join(lines), kb


# ── jobs ──────────────────────────────────────────────────────────────────────
def _make_job(admin_ids):
    async def tick(context: ContextTypes.DEFAULT_TYPE) -> None:
        owner = _owner(admin_ids)
        if owner is None:
            return
        st = _load()
        now = datetime.now()
        changed = False

        keep = []
        for r in st.get("items", []):
            try:
                due = datetime.fromisoformat(r["due"])
            except (KeyError, ValueError):
                continue
            if due <= now:
                try:
                    await context.bot.send_message(owner, f"⏰ Напоминание: {r['text']}")
                    changed = True
                    continue
                except Exception as e:  # noqa: BLE001 — retry next tick
                    log.warning("reminder send failed: %s", type(e).__name__)
            keep.append(r)
        if changed:
            st["items"] = keep

        today = now.date().isoformat()
        if now.hour >= HOUR and st.get("last_digest") != today:
            try:
                text, kb = await build_digest(context.bot, st, now)
                await context.bot.send_message(owner, text, parse_mode="HTML", reply_markup=kb,
                                               disable_web_page_preview=True)
                if st.get("answered") != st.get("last_digest"):
                    st["streak"] = 0  # yesterday's task was not marked done
                st["last_digest"] = today
                changed = True
            except Exception as e:  # noqa: BLE001 — try again on the next tick
                log.warning("digest send failed: %s", type(e).__name__)
        if changed:
            _save(st)

    return tick


def _make_handlers(admin_ids):
    async def cmd_remind(update, context):
        if not _is_owner(update, admin_ids):
            return
        arg = " ".join(context.args or [])
        parsed = parse_when(arg, datetime.now()) if arg else None
        if not parsed:
            await update.message.reply_text(
                "Формат: /remind когда текст\n"
                "• через 2ч позвонить\n• через 30м проверить бота\n• завтра 10:00 отправить клип\n"
                "• сегодня 20:00 …\n• 15.12 18:30 …\n• 18:30 …")
            return
        due, msg = parsed
        if not msg:
            await update.message.reply_text("После времени нужен текст напоминания.")
            return
        st = _load()
        items = st.setdefault("items", [])
        if len(items) >= MAX_PENDING:
            await update.message.reply_text(f"Уже {MAX_PENDING} напоминаний, удалите лишние через /unremind.")
            return
        items.append({"due": due.isoformat(timespec="minutes"), "text": msg[:500]})
        items.sort(key=lambda r: r["due"])
        _save(st)
        await update.message.reply_text(f"Напомню {due:%d.%m в %H:%M}: {msg[:200]}")

    async def cmd_list(update, context):
        if not _is_owner(update, admin_ids):
            return
        items = _load().get("items", [])
        if not items:
            await update.message.reply_text("Напоминаний нет.")
            return
        rows = [f"{i}. {datetime.fromisoformat(r['due']):%d.%m %H:%M} — {r['text'][:80]}"
                for i, r in enumerate(items, 1)]
        await update.message.reply_text("\n".join(rows) + "\n\nУдалить: /unremind номер")

    async def cmd_unremind(update, context):
        if not _is_owner(update, admin_ids):
            return
        st = _load()
        items = st.get("items", [])
        try:
            n = int((context.args or [""])[0])
            gone = items.pop(n - 1) if 1 <= n <= len(items) else None
        except (ValueError, IndexError):
            gone = None
        if gone is None:
            await update.message.reply_text("Укажите номер из /reminders.")
            return
        _save(st)
        await update.message.reply_text(f"Удалено: {gone['text'][:80]}")

    async def on_button(update, context):
        q = update.callback_query
        if not q or q.from_user.id not in admin_ids:
            return
        st = _load()
        if q.data == "rem:done":
            if st.get("answered") != st.get("last_digest"):
                st["streak"] = st.get("streak", 0) + 1
            st["answered"] = st.get("last_digest")
            await q.answer("Записал")
            await q.edit_message_reply_markup(None)
        else:
            st["answered"] = st.get("last_digest")
            st["streak"] = 0
            await q.answer("Перенесём")
            await q.edit_message_reply_markup(None)
        _save(st)

    return cmd_remind, cmd_list, cmd_unremind, on_button


def install(app, admin_ids) -> bool:
    try:
        if not admin_ids:
            log.warning("reminders: ADMIN_IDS empty — not installed")
            return False
        if app.job_queue is None:
            log.warning("reminders: no job queue — not installed")
            return False
        remind, lst, unremind, button = _make_handlers(admin_ids)
        app.add_handler(CommandHandler("remind", remind))
        app.add_handler(CommandHandler("reminders", lst))
        app.add_handler(CommandHandler("unremind", unremind))
        app.add_handler(CallbackQueryHandler(button, pattern=r"^rem:(done|skip)$"))
        app.job_queue.run_repeating(_make_job(admin_ids), interval=60, first=20, name="reminders")
        log.info("Reminders active (daily digest at %02d:00 local, owner=%s)", HOUR, _owner(admin_ids))
        return True
    except Exception as e:  # noqa: BLE001 — never break the bot
        log.warning("reminders not installed: %s", e)
        return False
