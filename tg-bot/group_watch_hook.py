"""Watch the shared OmniMindFlow workspace group: triage, react, reply, daily report.

Scope (deliberate): ONLY the OMF_* topics of one group are read and stored. Messages in
the group's other topics (personal/household/design-project topics) are never stored,
logged or analysed — the handler returns before touching them.

What it does, per incoming message in an OMF topic (never for the owner or bots):
  * classifies it (task / question / complaint / idea, plus deadlines found in the text);
  * puts a reaction so the author sees it was noticed (👍 task, 👀 complaint/question);
  * replies in text only when it is useful and cheap to be right:
      - a numbered task ("Задача номер …", "Генератор …", "ТЗ …", "Проект: …") →
        "записал в бэклог", the item is appended to group_backlog.jsonl;
      - a question addressed to the bot (mention or reply to the bot) → a short answer
        from the local LLM, grounded only in the recent messages of that topic;
    all replies are rate-limited (REPLIES_PER_HOUR, one per topic per 15 min);
  * logs everything to group_watch_log.jsonl (kept 30 days, gitignored).

Every day at REPORT_HOUR (local time, default 17) the owner gets a report in the private
chat: volumes per topic, captured tasks, complaints, deadlines, every reply/reaction the bot
made, what needs the owner personally, and any period the bot was offline.

Fail-soft: install() never raises; a failure here cannot stop the rest of the bot.
"""
from __future__ import annotations

import asyncio
import html
import json
import logging
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta

import group_tips
from telegram.ext import CommandHandler, MessageHandler, filters

log = logging.getLogger("group_watch")

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "group_watch_state.json")
LOG = os.path.join(HERE, "group_watch_log.jsonl")
BACKLOG = os.path.join(HERE, "group_backlog.jsonl")

def _load_client() -> dict:
    """Per-group settings (chat id, topics, quiet topics, routes) from a JSON file kept out of git
    (clients/<name>.json, see clients/example.json). No file = the defaults below, unchanged."""
    path = os.environ.get("GW_CLIENT_FILE") or os.path.join(HERE, "clients", "first.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


CLIENT = _load_client()
GROUP_ID = int(CLIENT.get("chat_id") or os.environ.get("GW_CHAT_ID") or 0)   # tg-bot/.env or the client file (private id, not committed)
# topic id -> name. Only these are ever read. id 1 is the General topic (no thread id).
TOPICS = {
    1: "OMF_аналитика", 18: "OMF_разработка", 32: "OMF_генератор идей", 51: "OMF_источник",
    101: "OMF_Бэклог", 240: "OMF", 571: "OMF_ДВЕсти", 697: "OMF_запросы", 922: "OMF_основа основ",
}
REPORT_HOUR = int(os.environ.get("GW_REPORT_HOUR", "17") or 17)
REPLIES_PER_HOUR = int(os.environ.get("GW_REPLIES_PER_HOUR", "12") or 12)
TOPIC_COOLDOWN_MIN = 5
TIP_HOUR = int(os.environ.get("GW_TIP_HOUR", "12") or 12)
TIP_LAST_HOUR = 20
TIP_QUIET_MIN = 45
# Topics where the customer asked for no reactions, replies or tips ("комменты пишу только я"); photos are still saved.
QUIET_TOPICS = {int(x) for x in os.environ.get("GW_QUIET_TOPICS", "772,1160").replace(" ", "").split(",") if x.isdigit()}
if CLIENT.get("quiet_topics") is not None:
    QUIET_TOPICS = {int(x) for x in CLIENT["quiet_topics"]}
if CLIENT.get("topics"):
    TOPICS = {int(k): v for k, v in CLIENT["topics"].items()}
_TIPS_OFF = re.compile(r"(без|не надо|хватит|отключи|убери)\s+(всех\s+)?совет", re.I)
_TIPS_ON = re.compile(r"(включи|верни|можно)\s+совет", re.I)
TOPIC_STAT_HOUR = int(os.environ.get("GW_TOPIC_STAT_HOUR", "10") or 10)
RETENTION_DAYS = 30
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
OLLAMA_MODEL = os.environ.get("GW_MODEL", "qwen2.5:7b")
USE_LLM = os.environ.get("GW_LLM", "") == "1"

# ── photos: saved to a local folder so the owner (and Claude, on request) can look at them ───────
MEDIA_DIR = os.environ.get("GW_MEDIA_DIR") or os.path.normpath(os.path.join(HERE, "..", "..", "OmniMindFlow", "group_media"))


def _topic_title(topic: int) -> str:
    try:
        with open(os.path.join(MEDIA_DIR, "topics.json"), encoding="utf-8") as f:
            return json.load(f).get(str(topic)) or f"topic_{topic}"
    except (OSError, ValueError):
        return TOPICS.get(topic) or f"topic_{topic}"


async def _save_photo(msg, topic: int, user, context) -> str | None:
    try:
        folder = os.path.join(MEDIA_DIR, re.sub(r"[^\w\-]+", "_", _topic_title(topic), flags=re.U).strip("_")[:50] or "topic")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"{msg.message_id}.jpg")
        f = await context.bot.get_file(msg.photo[-1].file_id)
        await f.download_to_drive(path)
        ctx = ""
        rt = msg.reply_to_message
        if rt and rt.message_id != topic:
            ctx = ((rt.text or rt.caption or "")[:300])
        _append(os.path.join(MEDIA_DIR, "index.jsonl"), {
            "id": msg.message_id, "topic": _topic_title(topic), "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "from": user.first_name or "?", "caption": (msg.caption or "")[:400], "reply_to_text": ctx,
            "file": os.path.relpath(path, MEDIA_DIR)})
        return path
    except Exception as e:  # noqa: BLE001
        log.warning("photo save failed: %s", type(e).__name__)
        return None


# ── classification ───────────────────────────────────────────────────────────
_TASK_HEAD = re.compile(r"^\s*(?:[\W_]{0,4})(задача|генератор|тз|проект|поручение)\b", re.I)
_TASK = re.compile(r"\b(надо|нужно|необходимо|прошу|просьба|сделай|сделать|разработать|добавить|подготовь|требуется)\b", re.I)
_COMPLAINT = re.compile(r"(негодует|не нра|не нравится|хаос|сбоит|глюч|баг|не работает|ошибк|путаниц|паник|неудобно|дискомфорт|некорректн)", re.I)
_IDEA = re.compile(r"\b(идея|а что если|можно сделать|предлагаю|давай сделаем)\b", re.I)
_DEADLINE = re.compile(r"(?:дедлайн|срок)\s*[:\-]?\s*([^\n]{3,60})", re.I)
_DATE = re.compile(r"\b(\d{1,2}\.\d{1,2}(?:\.\d{2,4})?)(?:\s*(?:в|,)?\s*(\d{1,2}:\d{2}))?")
_OWNER_HANDLE = re.escape(os.environ.get("GW_OWNER_HANDLE", "").strip().lstrip("@"))   # owner's @username lives in .env, not in the public repo
_OWNER_PING = re.compile("|".join(x for x in (_OWNER_HANDLE, "виктор", "заказчик негодует") if x), re.I)


def classify(text: str) -> dict:
    t = text or ""
    head = _TASK_HEAD.match(t)
    deadline = None
    m = _DEADLINE.search(t)
    if m:
        deadline = m.group(1).strip()
    elif head and (d := _DATE.search(t)):
        deadline = " ".join(x for x in d.groups() if x)
    return {
        "task": bool(head) or (bool(_TASK.search(t)) and len(t) > 40),
        "numbered_task": bool(head),
        "question": "?" in t,
        "complaint": bool(_COMPLAINT.search(t)),
        "idea": bool(_IDEA.search(t)),
        "deadline": deadline,
        "pings_owner": bool(_OWNER_PING.search(t)),
    }


def _title(text: str) -> str:
    first = next((ln.strip() for ln in (text or "").splitlines() if ln.strip()), "")
    return first[:90]


# ── state / log ───────────────────────────────────────────────────────────────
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


def _append(path: str, rec: dict) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _read(path: str) -> list[dict]:
    rows: list[dict] = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return rows


def _prune(now: datetime) -> None:
    cut = (now - timedelta(days=RETENTION_DAYS)).isoformat()
    rows = [r for r in _read(LOG) if r.get("ts", "") >= cut]
    with open(LOG, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ── LLM answer (local Ollama), Russian-only ───────────────────────────────────
_FOREIGN = re.compile(r"[Ͱ-Ͽ֐-ࣿ฀-໿ᄀ-ᇿ぀-ヿ"
                      r"㐀-䶿一-鿿가-힯豈-﫿]")


# A small model invents commitments and claims actions nobody took. Any answer that promises,
# dates something, or says it already asked someone is dropped (the caller falls back to the
# plain hand-off to the owner).
_PROMISE = re.compile(
    r"(добавит|сделает|сделаем|сделаю|будет готов|будут готов|подготовит|реализует|исправит|"
    r"спросил|спрошу|уточнил|уточню|передал|напишет|ответит|"
    r"завтра|сегодня|скоро|в течение|на этой неделе|на следующей|через\s+\d|\d{1,2}\.\d{1,2}|"
    r"\bгарантир|обещ)", re.I)


def _ask_llm(question: str, context: list[str]) -> str | None:
    system = (
        "Ты — бот OmniMindFlow в рабочей группе, пишешь от лица команды Виктора. Стиль как у Виктора: "
        "коротко (1–3 предложения, до 350 знаков), на «ты», тепло и по-дружески, без канцелярита и "
        "оборотов вроде «в соответствии с», можно одну эмодзи. Отвечай только по фактам из переданной "
        "переписки. Не обещай сроки, цены и результат. Если ответа в переписке нет — честно скажи это и "
        "добавь, что спросишь у Виктора. Только русский язык."
    )
    user = "Последние сообщения темы:\n" + "\n".join(context[-15:]) + f"\n\nВопрос к боту: {question}"
    body = json.dumps({"model": OLLAMA_MODEL, "stream": False, "options": {"temperature": 0.2},
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode()
    for _ in range(2):
        try:
            req = urllib.request.Request(OLLAMA_URL, body, {"Content-Type": "application/json"})
            out = json.load(urllib.request.urlopen(req, timeout=90))["message"]["content"].strip()
        except Exception as e:  # noqa: BLE001
            log.warning("llm failed: %s", type(e).__name__)
            return None
        if out and not _FOREIGN.search(out) and not _PROMISE.search(out) and 20 <= len(out) <= 600:
            return out
    return None


# ── photo replies (local vision model) ────────────────────────────────────────────────────────
VISION_ON = os.environ.get("GW_VISION", "0") == "1"
VISION_MODEL = os.environ.get("GW_VISION_MODEL", "qwen2.5vl:7b")
_VIS_SKIP = re.compile(r"\bSKIP\b")
_VIS_BAD = re.compile(r"(диагноз|вылеч|точно (болен|больн)|\d[\d\s]*(₽|руб))", re.I)


def _describe_photo(path: str, caption: str, ctx: str, topic_label: str) -> str | None:
    """One short, useful remark about a photo, or None (people/faces, unclear, unsafe wording)."""
    import base64
    system = (
        "Ты — бот в рабочей группе, пишешь по-русски, коротко (1–3 предложения, до 350 знаков), на «ты», "
        "тепло и по-дружески, одна эмодзи максимум. Тебе показали фото. Скажи, что на нём, и дай ОДИН "
        "конкретный полезный совет или замечание по делу (дизайн, ремонт, покупка, безопасность, текст на "
        "скриншоте). Правила: не называй цены и характеристики, которых не видно на фото; не ставь диагнозов "
        "и не давай лечения; ничего не обещай и не называй сроков; если на фото человек или лицо — ответь "
        "ровно одним словом SKIP; если смысл фото неясен — ответь ровно SKIP."
    )
    user = f"Тема: {topic_label}\n" + (f"Подпись: {caption}\n" if caption else "") + (f"Это ответ на: {ctx}\n" if ctx else "")
    with open(path, "rb") as f:
        img = base64.b64encode(f.read()).decode()
    body = json.dumps({"model": VISION_MODEL, "stream": False, "keep_alive": "2m", "options": {"temperature": 0.2},
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user, "images": [img]}]}).encode()
    try:
        req = urllib.request.Request(OLLAMA_URL, body, {"Content-Type": "application/json"})
        out = json.load(urllib.request.urlopen(req, timeout=240))["message"]["content"].strip()
    except Exception as e:  # noqa: BLE001
        log.warning("vision failed: %s", type(e).__name__)
        return None
    if not out or _VIS_SKIP.search(out) or _FOREIGN.search(out) or _PROMISE.search(out) or _VIS_BAD.search(out):
        return None
    return out if 20 <= len(out) <= 600 else None


# ── tools the customer can ask the bot for (read-only, via the owner's Telethon session) ─────────
import subprocess  # noqa: E402

TOOLS_SCRIPT = os.environ.get("GW_TOOLS_SCRIPT") or os.path.normpath(
    os.path.join(HERE, "..", "..", "OmniMindFlow", "backend", "scripts", "group_tools.py"))
TOPIC_LIMIT = int(os.environ.get("GW_TOPIC_LIMIT", "40") or 40)
_ASK_COUNT = re.compile(r"(сколько|посчита|подсчит|количеств).{0,30}\bтем", re.I | re.S)
_ASK_SEARCH = re.compile(r"\bнайд", re.I)


def _run_tool(*args: str) -> dict | None:
    if not os.path.exists(TOOLS_SCRIPT):
        return None
    try:
        r = subprocess.run(["py", "-3.13", "-X", "utf8", TOOLS_SCRIPT, *args], capture_output=True, text=True,
                           encoding="utf-8", timeout=120, cwd=os.path.dirname(os.path.dirname(TOOLS_SCRIPT)))
        out = json.loads((r.stdout or "").strip().splitlines()[-1])
        return None if "error" in out else out
    except Exception as e:  # noqa: BLE001
        log.warning("tool failed: %s", type(e).__name__)
        return None


def _phrases(text: str) -> list[str]:
    found = re.findall(r"^\s*[\-•–]\s*(.{3,60}?)\s*$", text, re.M)
    found += re.findall(r"[«\"“](.{3,60}?)[»\"”]", text)
    if not found:
        m = re.search(r"словосочетани\w*\s*[:\-]\s*(.{3,60})", text, re.I)
        found = [m.group(1).strip()] if m else []
    out: list[str] = []
    for f in found:
        f = f.strip(" .;")
        if f and f.lower() not in {x.lower() for x in out}:
            out.append(f)
    return out[:3]


def topics_line() -> str | None:
    d = _run_tool("topics")
    if not d:
        return None
    n = d["count"]
    left = max(TOPIC_LIMIT - n, 0)
    return f"Тем в сообществе: {n}. До {TOPIC_LIMIT} не хватает: {left}." if left else f"Тем в сообществе: {n}. Планка в {TOPIC_LIMIT} достигнута 🎉"


def search_answer(phrases: list[str]) -> str | None:
    lines = []
    for ph in phrases:
        d = _run_tool("search", ph)
        if d is None:
            return None
        hits = d["hits"]
        if not hits:
            lines.append(f"«{html.escape(ph)}»: нигде не встречается.")
        else:
            lines.append(f"«{html.escape(ph)}» нашёл в темах: " + ", ".join(
                f'<a href="https://t.me/c/{str(GROUP_ID)[4:]}/{h["topic"]}">{html.escape(h["title"])}</a> ({h["n"]})' for h in hits))
    return "\n".join(lines) if lines else None


def tool_reply(text: str) -> str | None:
    """Answer 'count topics' / 'find phrase' requests addressed to the bot; None = not a tool request."""
    if _ASK_COUNT.search(text):
        t = topics_line()
        return ("🤖 " + t) if t else None
    if _ASK_SEARCH.search(text):
        ph = _phrases(text)
        if ph:
            a = search_answer(ph)
            return ("🤖 " + a) if a else None
    return None


# ── «Требование: …» → copy into the right project's request topic ─────────────────────────────
_REQ = re.compile(r"^\s*(#?\s*требовани[ея]|#req)\b[:\s-]*", re.I)
_ROUTES = [   # (regex over the text, request topic id, label)
    (re.compile(r"omf|omnimind|профил|генератор|канал бот|бот\b", re.I), 697, "OMF_запросы"),
    (re.compile(r"diz|дизайн|ремонт|павлин|закупк|референс|квартир", re.I), 667, "DIZ_запросы"),
    (re.compile(r"плz|платформ|\bz\b|телеграм|тг\b|баг", re.I), 539, "ПЛZ_бэклог"),
    (re.compile(r"live|быт|здоров|сон\b|еда|витамин|питом|кошк", re.I), 715, "Live_запросы"),
]


_EXPLICIT = [   # an explicit project name beats keyword guessing
    (re.compile(r"\b(omf|omnimindflow)\b", re.I), 697, "OMF_запросы"),
    (re.compile(r"\b(diz|dad)\b|павлин", re.I), 667, "DIZ_запросы"),
    (re.compile(r"плz|\bplz\b|\bz-?платформ", re.I), 539, "ПЛZ_бэклог"),
    (re.compile(r"\blive\b", re.I), 715, "Live_запросы"),
]


def _client_routes(key: str, default: list) -> list:
    """Routes from the client file: [{"pattern": regex, "topic": id, "label": name}, ...]."""
    items = CLIENT.get(key)
    if not items:
        return default
    return [(re.compile(i["pattern"], re.I), int(i["topic"]), i["label"]) for i in items]


_ROUTES = _client_routes("routes", _ROUTES)
_EXPLICIT = _client_routes("explicit", _EXPLICIT)


def route_requirement(text: str) -> tuple[int, str] | None:
    body = _REQ.sub("", text, count=1)
    for rx, tid, label in _EXPLICIT + _ROUTES:
        if rx.search(body):
            return tid, label
    return None


# ── rate limiting ─────────────────────────────────────────────────────────────
def _may_reply(st: dict, topic: int, now: float) -> bool:
    hist = [t for t in st.get("reply_times", []) if now - t < 3600]
    st["reply_times"] = hist
    if len(hist) >= REPLIES_PER_HOUR:
        return False
    last = st.get("topic_last", {}).get(str(topic), 0)
    return now - last >= TOPIC_COOLDOWN_MIN * 60


def _mark_reply(st: dict, topic: int, now: float) -> None:
    st.setdefault("reply_times", []).append(now)
    st.setdefault("topic_last", {})[str(topic)] = now


# ── handler ───────────────────────────────────────────────────────────────────
def _make_handler(admin_ids):
    async def on_msg(update, context):
        msg = update.effective_message
        if not msg or not update.effective_chat or update.effective_chat.id != GROUP_ID:
            return
        topic = msg.message_thread_id or 1
        rq_text = (msg.text or "").strip()
        if (rq_text and _REQ.match(rq_text) and update.effective_user and not update.effective_user.is_bot
                and update.effective_user.id not in admin_ids):
            body = _REQ.sub("", rq_text, count=1).strip()
            dest = route_requirement(rq_text)
            if not body:
                await msg.reply_text("🤖 Напиши требование после слова «Требование:», и я отправлю его в нужную тему.")
            elif not dest:
                await msg.reply_text("🤖 К какому проекту это относится: OMF, DIZ, Live или ПЛZ? Добавь название в начало, и я отправлю в нужную тему.")
            elif dest[0] == topic:
                await msg.reply_text("🤖 Требование уже лежит в нужной теме 👌")
            else:
                link = f"https://t.me/c/{str(GROUP_ID)[4:]}/{topic}/{msg.message_id}" if str(GROUP_ID).startswith("-100") else ""
                try:
                    await context.bot.send_message(GROUP_ID, "📌 <b>Требование</b>\n" + html.escape(body[:1500])
                                                   + (f"\n\n<a href=\"{link}\">исходное сообщение</a>" if link else ""),
                                                   message_thread_id=dest[0], parse_mode="HTML", disable_web_page_preview=True)
                    await msg.reply_text(f"🤖 Положил в «{dest[1]}» ✅")
                    _append(LOG, {"ts": datetime.now().isoformat(timespec="seconds"), "topic": topic, "re": msg.message_id,
                                  "bot_action": {"routed": dest[1]}})
                except Exception as e:  # noqa: BLE001
                    log.warning("route failed: %s", type(e).__name__)
            return
        if msg.photo and update.effective_user and not update.effective_user.is_bot:
            ppath = await _save_photo(msg, topic, update.effective_user, context)
            st_v = _load()
            first_of_album = not msg.media_group_id or st_v.get("last_album") != msg.media_group_id
            cap_v = (msg.caption or "").lower()
            un_v = (context.bot.username or "").lower()
            asked_v = bool((un_v and f"@{un_v}" in cap_v) or "?" in cap_v or (
                msg.reply_to_message and msg.reply_to_message.from_user
                and msg.reply_to_message.from_user.id == context.bot.id))
            if ppath and update.effective_user.id not in admin_ids and not asked_v and topic not in QUIET_TOPICS:
                try:
                    await msg.set_reaction("👀")
                except Exception as e:  # noqa: BLE001
                    log.warning("reaction failed: %s", type(e).__name__)
            if (VISION_ON and ppath and asked_v and topic not in QUIET_TOPICS and first_of_album and update.effective_user.id not in admin_ids
                    and not st_v.get("tips_off") and _may_reply(st_v, topic, time.time())):
                if msg.media_group_id:
                    st_v["last_album"] = msg.media_group_id
                rt = msg.reply_to_message
                ctx_v = ((rt.text or rt.caption or "")[:300]) if rt and rt.message_id != topic else ""
                remark = await asyncio.to_thread(_describe_photo, ppath, msg.caption or "", ctx_v, _topic_title(topic))
                if remark:
                    await msg.reply_text("🤖 " + html.escape(remark), parse_mode="HTML")
                    _mark_reply(st_v, topic, time.time())
                    _append(LOG, {"ts": datetime.now().isoformat(timespec="seconds"), "topic": topic,
                                  "bot_action": {"photo_reply": True}})
                _save(st_v)
        if topic not in TOPICS:
            # Personal / other topics: content is never stored or logged. Only (a) a bare activity
            # timestamp so tips do not interrupt a live conversation, and (b) the opt-out phrase
            # when the message is addressed to the bot (checked in memory, then dropped).
            if topic in group_tips.TIPS:
                st0 = _load()
                st0.setdefault("activity", {})[str(topic)] = time.time()
                t0 = (msg.text or "").lower()
                uname = (context.bot.username or "").lower()
                if uname and f"@{uname}" in t0:
                    if _TIPS_OFF.search(t0):
                        st0["tips_off"] = True
                        await msg.reply_text("🤖 Хорошо, советов больше не будет. Захочешь вернуть — напиши «@%s включи советы»." % context.bot.username)
                    elif _TIPS_ON.search(t0):
                        st0["tips_off"] = False
                        await msg.reply_text("🤖 Вернул. Буду писать редко и по делу.")
                _save(st0)
            # Every other topic still gets attention: a reaction, a hand-off acknowledgement for
            # questions addressed to the bot, and a pending counter for the daily report. The text is
            # classified in memory only; nothing about its content is stored.
            u0 = update.effective_user
            t1 = (msg.text or msg.caption or "").strip()
            if topic in QUIET_TOPICS:
                return
            if u0 and not u0.is_bot and u0.id not in admin_ids and t1:
                c1 = classify(t1)
                uname1 = (context.bot.username or "").lower()
                addr1 = bool(uname1 and f"@{uname1}" in t1.lower()) or bool(
                    msg.reply_to_message and msg.reply_to_message.from_user
                    and msg.reply_to_message.from_user.id == context.bot.id)
                em1 = "👍" if (c1["task"] or c1["idea"]) else ("👀" if (c1["complaint"] or c1["question"] or addr1) else None)
                did1: dict = {}
                if em1:
                    try:
                        await msg.set_reaction(em1)
                        did1["reaction"] = em1
                    except Exception as e:  # noqa: BLE001
                        log.warning("reaction failed: %s", type(e).__name__)
                st1 = _load()
                now1 = time.time()
                if addr1 and c1["question"] and not (_TIPS_OFF.search(t1.lower()) or _TIPS_ON.search(t1.lower())):
                    if _may_reply(st1, topic, now1):
                        try:
                            await msg.reply_text("🤖 Принял вопрос, передам Виктору 👌")
                            _mark_reply(st1, topic, now1)
                            did1["handoff"] = True
                        except Exception as e:  # noqa: BLE001
                            log.warning("reply failed: %s", type(e).__name__)
                    pend = st1.setdefault("pending", {}).setdefault(str(topic), {"n": 0, "first": msg.message_id})
                    pend["n"] += 1
                _save(st1)
                if did1:
                    _append(LOG, {"ts": datetime.now().isoformat(timespec="seconds"), "topic": topic,
                                  "re": msg.message_id, "bot_action": did1})
            return
        user = update.effective_user
        if not user or user.is_bot:
            return
        text = (msg.text or msg.caption or "").strip()
        is_owner = user.id in admin_ids
        c = classify(text)
        kind = "poll" if msg.poll else ("media" if (msg.photo or msg.video or msg.document) else "text")
        rec = {"ts": datetime.now().isoformat(timespec="seconds"), "topic": topic, "id": msg.message_id,
               "from": user.first_name or "?", "owner": is_owner, "kind": kind, "text": text[:600],
               "flags": {k: v for k, v in c.items() if v}}
        bot_username = (context.bot.username or "").lower()
        addressed = bool(bot_username and f"@{bot_username}" in text.lower()) or bool(
            msg.reply_to_message and msg.reply_to_message.from_user
            and msg.reply_to_message.from_user.id == context.bot.id)
        if addressed and c["question"]:
            rec["flags"]["pings_owner"] = True
        _append(LOG, rec)
        if is_owner:
            st_o = _load()
            if st_o.get("pending", {}).pop(str(topic), None) is not None:
                _save(st_o)
        if is_owner or not (text or kind != "text"):
            return

        st = _load()
        now = time.time()

        # reaction: cheap acknowledgement (what the customer asked for explicitly)
        emoji = "👍" if (c["task"] or c["idea"]) else ("👀" if (c["complaint"] or c["question"] or addressed) else None)
        did: dict = {}
        if emoji:
            try:
                await msg.set_reaction(emoji)
                did["reaction"] = emoji
            except Exception as e:  # noqa: BLE001
                log.warning("reaction failed: %s", type(e).__name__)

        reply_text = None
        if c["numbered_task"] and _may_reply(st, topic, now):
            _append(BACKLOG, {"ts": rec["ts"], "topic": TOPICS[topic], "msg_id": msg.message_id, "title": _title(text),
                              "deadline": c["deadline"], "status": "new", "from": rec["from"]})
            reply_text = f"🤖 Принято! Закинул в бэклог: «{html.escape(_title(text))}». Сроки скажет Виктор, когда прикинет."
            did["backlog"] = True
        elif addressed and (_ASK_COUNT.search(text) or (_ASK_SEARCH.search(text) and _phrases(text))):
            ans = await asyncio.to_thread(tool_reply, text)
            reply_text = ans or "🤖 Не получилось сейчас, повторю чуть позже — Виктору передал 👌"
            did["tool"] = bool(ans)
            if not ans:
                did["handoff"] = True
        elif addressed and c["question"] and _may_reply(st, topic, now):
            # A 7B local model invents promises and claims actions nobody took ("спросил у Виктора"),
            # so by default the bot only acknowledges and hands the question to the owner (it shows up
            # in the daily report under "ждёт лично вас"). GW_LLM=1 enables grounded LLM answers.
            ans = None
            if USE_LLM:
                ctx = [f"{r['from']}: {r['text'][:200]}" for r in _read(LOG) if r.get("topic") == topic and r.get("text")]
                ans = await asyncio.to_thread(_ask_llm, text, ctx)
            reply_text = ("🤖 " + html.escape(ans)) if ans else "🤖 Принял вопрос, передам Виктору 👌"
            did["handoff"] = True
            did["llm"] = bool(ans)
        if reply_text:
            try:
                await msg.reply_text(reply_text, parse_mode="HTML", disable_web_page_preview=True)
                _mark_reply(st, topic, now)
                did["reply"] = reply_text[:300]
            except Exception as e:  # noqa: BLE001
                log.warning("reply failed: %s", type(e).__name__)
        if did:
            _append(LOG, {"ts": datetime.now().isoformat(timespec="seconds"), "topic": topic, "re": msg.message_id,
                          "bot_action": did})
        _save(st)

    return on_msg


# ── daily report ──────────────────────────────────────────────────────────────
def build_report(rows: list[dict], backlog: list[dict], gaps: list[str], since: str, pending: dict | None = None) -> str:
    msgs = [r for r in rows if "bot_action" not in r and r.get("ts", "") >= since]
    acts = [r for r in rows if "bot_action" in r and r.get("ts", "") >= since]
    lines = [f"<b>Отчёт по группе OMF</b> — {datetime.now():%d.%m %H:%M}"]
    if not msgs:
        lines.append("Новых сообщений в темах OMF: нет.")
    else:
        by: dict[str, int] = {}
        for r in msgs:
            by[TOPICS.get(r["topic"], str(r["topic"]))] = by.get(TOPICS.get(r["topic"], str(r["topic"])), 0) + 1
        who = sorted({r["from"] for r in msgs if not r.get("owner")})
        lines.append(f"Сообщений: {len(msgs)} (" + ", ".join(f"{k} {v}" for k, v in sorted(by.items(), key=lambda x: -x[1])) + ")")
        if who:
            lines.append("Писали: " + ", ".join(who))
    tasks = [r for r in msgs if r.get("flags", {}).get("numbered_task") and not r.get("owner")]
    if tasks:
        lines.append("\n<b>Новые задачи</b>")
        lines += [f"• {_title(r['text'])} ({TOPICS.get(r['topic'])})" for r in tasks[:8]]
    comp = [r for r in msgs if r.get("flags", {}).get("complaint") and not r.get("owner")]
    if comp:
        lines.append("\n<b>Замечания и недовольство</b>")
        lines += [f"• {r['text'][:110].replace(chr(10), ' ')}" for r in comp[:6]]
    dl = [(r["flags"]["deadline"], r) for r in msgs if r.get("flags", {}).get("deadline")]
    if dl:
        lines.append("\n<b>Сроки в сообщениях</b>")
        lines += [f"• {d} — {_title(r['text'])[:60]}" for d, r in dl[:6]]
    need = [r for r in msgs if r.get("flags", {}).get("pings_owner") and not r.get("owner")]
    if need:
        lines.append("\n<b>Ждёт лично вас</b>")
        lines += [f"• {r['text'][:110].replace(chr(10), ' ')}" for r in need[:6]]
    if acts:
        reacts = sum(1 for a in acts if a["bot_action"].get("reaction"))
        replies = [a for a in acts if a["bot_action"].get("reply")]
        tips = sum(1 for a in acts if a["bot_action"].get("tip"))
        lines.append(f"\n<b>Что сделал бот</b>: советов {tips}, реакций {reacts}, ответов {len(replies)}, в бэклог {sum(1 for a in acts if a['bot_action'].get('backlog'))}")
        for a in replies[:6]:
            lines.append(f"• {a['bot_action']['reply'][:140]}")
        hand = sum(1 for a in replies if a["bot_action"].get("handoff"))
        if hand:
            lines.append(f"Вопросов передано вам: {hand} (см. «Ждёт лично вас»)")
    if pending:
        lines.append("\n<b>Вопросы к боту без вашего ответа (по темам)</b>")
        for tid, v in list(pending.items())[:8]:
            lines.append(f"• {_topic_title(int(tid))}: {v['n']}")
    outside = [a for a in acts if a.get("topic") not in TOPICS]
    if outside:
        lines.append(f"Вне тем OMF: реакций {sum(1 for a in outside if a['bot_action'].get('reaction'))}, "
                     f"ответов на фото {sum(1 for a in outside if a['bot_action'].get('photo_reply'))} (текст не сохраняется)")
    open_backlog = [b for b in backlog if b.get("status") == "new"]
    if open_backlog:
        lines.append(f"\nВ бэклоге ждёт разбора: {len(open_backlog)}")
    if gaps:
        lines.append("\n⚠ Бот был выключен, сообщения за это время не обработаны: " + "; ".join(gaps[-3:]))
    text = "\n".join(lines)
    return text[:3900]


def _make_job(admin_ids):
    async def tick(context):
        owner = min(admin_ids) if admin_ids else None
        st = _load()
        now = datetime.now()
        st["heartbeat"] = now.isoformat(timespec="seconds")
        today = now.date().isoformat()
        if owner and now.hour >= REPORT_HOUR and st.get("last_report") != today:
            since = st.get("last_report_ts") or (now - timedelta(days=1)).isoformat()
            text = build_report(_read(LOG), _read(BACKLOG), st.get("gaps", []), since, st.get("pending"))
            try:
                await context.bot.send_message(owner, text, parse_mode="HTML", disable_web_page_preview=True)
                st["last_report"] = today
                st["last_report_ts"] = now.isoformat(timespec="seconds")
                st["gaps"] = []
                _prune(now)
            except Exception as e:  # noqa: BLE001 — retry next tick
                log.warning("report send failed: %s", type(e).__name__)
        if TIP_HOUR <= now.hour <= TIP_LAST_HOUR and st.get("last_tip") != today:
            st["quiet_topics"] = sorted(QUIET_TOPICS)
            picked = group_tips.pick(st, time.time(), TIP_QUIET_MIN, now.weekday(), st.get("activity", {}))
            if picked:
                try:
                    await context.bot.send_message(GROUP_ID, picked[1], message_thread_id=picked[0], parse_mode="HTML",
                                                   disable_web_page_preview=True)
                    st["last_tip"] = today
                    _append(LOG, {"ts": now.isoformat(timespec="seconds"), "topic": picked[0], "bot_action": {"tip": True}})
                except Exception as e:  # noqa: BLE001
                    log.warning("tip send failed: %s", type(e).__name__)
        if now.hour >= TOPIC_STAT_HOUR and st.get("last_topic_stat") != today:
            line = await asyncio.to_thread(topics_line)
            if line:
                try:
                    await context.bot.send_message(GROUP_ID, "🤖 " + line, message_thread_id=922)
                    st["last_topic_stat"] = today
                except Exception as e:  # noqa: BLE001
                    log.warning("topic stat send failed: %s", type(e).__name__)
        _save(st)

    return tick


def install(app, admin_ids) -> bool:
    try:
        if not admin_ids or app.job_queue is None or not GROUP_ID:
            log.warning("group_watch: no admin ids / job queue / GW_CHAT_ID — not installed")
            return False
        st = _load()
        hb = st.get("heartbeat")
        if hb:
            try:
                gap = datetime.now() - datetime.fromisoformat(hb)
                if gap > timedelta(minutes=15):
                    st.setdefault("gaps", []).append(f"{hb[5:16].replace('T', ' ')} → {datetime.now():%m-%d %H:%M}")
            except ValueError:
                pass
        st["heartbeat"] = datetime.now().isoformat(timespec="seconds")
        _save(st)
        async def cmd_tips(update, context):
            u = update.effective_user
            if not u or u.id not in admin_ids or update.effective_chat.type != "private":
                return
            arg = (context.args[0].lower() if context.args else "")
            st1 = _load()
            if arg in ("on", "off"):
                st1["tips_off"] = arg == "off"
                _save(st1)
            await update.message.reply_text("Советы в группе: " + ("выключены" if st1.get("tips_off") else "включены")
                                            + f" (пн/ср/пт в {TIP_HOUR}:00, не чаще раза в день). /tips on | off")
        app.add_handler(CommandHandler("tips", cmd_tips))
        app.add_handler(MessageHandler(filters.Chat(GROUP_ID) & ~filters.StatusUpdate.ALL, _make_handler(admin_ids)), group=7)
        app.job_queue.run_repeating(_make_job(admin_ids), interval=60, first=30, name="group_watch")
        log.info("Group watch active (%d OMF topics, report %02d:00, replies <=%d/h, all topics)", len(TOPICS), REPORT_HOUR, REPLIES_PER_HOUR)
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("group_watch not installed: %s", e)
        return False
