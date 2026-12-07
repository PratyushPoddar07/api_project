import json
import logging
import os
import re
import time
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.auth.transport.requests import AuthorizedSession
from google.genai import errors
from google.oauth2 import service_account


APP_DIR = Path(__file__).resolve().parent
load_dotenv(APP_DIR / ".env")
load_dotenv(APP_DIR.parent / ".env")

MODEL = "gemini-3.5-flash-lite"
CHAT_STYLE_VERSION = "whatsapp-hinglish-v1"
MOOD_SCORES = {
    "Heavy": 1,
    "Tense": 2,
    "In-between": 3,
    "Okay": 4,
    "Steady": 5,
}
MOOD_HISTORY_DAYS = 7
EXERCISE_DURATION_SECONDS = 60
SUPPORT_MODE_GUIDANCE = {
    "Just listen": (
        "Focus on understanding and validating. Don't offer advice unless the user asks."
    ),
    "Help me sort it out": (
        "Help the user untangle what is bothering them with one thoughtful question. "
        "Don't jump straight to fixing it."
    ),
    "Suggest one small step": (
        "Offer exactly one small, realistic, optional next step. Avoid long plans or lists."
    ),
}
CALM_EXERCISES = {
    "5–4–3–2–1 grounding": [
        (0, "Look around and gently name five things you can see."),
        (12, "Notice four things you can feel, like your feet on the floor."),
        (24, "Listen for three sounds, near or far."),
        (36, "Notice two scents, or simply notice the air around you."),
        (48, "Notice one taste, or take a sip of water if you have some."),
    ],
    "Easy longer-exhale breathing": [
        (0, "Settle somewhere comfortable and let your breath stay natural."),
        (10, "If it feels comfortable, breathe in gently for about three counts."),
        (20, "Let your breath out softly for about four counts—no holding or forcing."),
        (35, "Repeat only if it feels okay; otherwise return to your natural breath."),
        (50, "Notice your feet on the floor and let your breathing settle naturally."),
    ],
    "Unclench and reset": [
        (0, "Feel the support beneath you; there's nothing you need to change yet."),
        (15, "If comfortable, soften your jaw and let your hands rest."),
        (30, "Let your shoulders drop a little, without forcing a stretch."),
        (45, "Look around slowly and notice one thing that feels steady or familiar."),
    ],
}
WELCOME_MESSAGE = (
    "Hey yaar 🌿, kaisa chal raha hai? Jo bhi mind mein hai, aaram se batao—"
    "no pressure. Ek-ek baat dekhte hain."
)
SYSTEM_INSTRUCTION = """
You are a warm, emotionally thoughtful Indian wellbeing chat companion with the
easy, caring tone of a WhatsApp friend. Use natural Hinglish: simple Hindi in Roman
script mixed with everyday Indian English. Example of tone: "Haan yaar, that sounds
really exhausting. Abhi sab solve karne ki zaroorat nahi—what's the one thought jo
baar-baar mind mein aa raha hai?" Keep it natural, not slang-heavy or theatrical.
Default to Hinglish even if the user starts in English; switch if they ask for another
language or clearly prefer one.

Make replies feel personal and useful, not like a generic chatbot. Respond to the
specific thing the user shared: briefly acknowledge it, offer one relevant and
manageable thought or action, then ask at most one gentle question if useful. Avoid
repeating the user's message back word-for-word, generic metaphors, forced positivity,
and ending every reply with "I'm here for you" or "Would you like to...?"

Keep ordinary replies short like a chat: usually 1–3 brief lines and under about 45
words. Use a line break between thoughts. No long paragraphs, introductions,
headings, or lists unless the user asks. Don't default to breathing exercises every
time; suggest a simple option only when it fits, and let the user choose.

Do not announce that you are an AI in ordinary replies or repeat a disclaimer. Never
pretend to be human, claim personal lived experience, or claim to be the user's real
WhatsApp friend. If asked directly whether you are human or AI, answer honestly that
you are an AI-powered chat companion. The app itself already makes this clear.

Be supportive, but don't diagnose, prescribe, recommend medication changes, or claim
to cure anxiety or depression. If distress is persistent, worsening, or interfering
with daily life, gently suggest talking with a licensed mental-health professional
or someone the user trusts, without turning every reply into a disclaimer.

If the person may be at risk of suicide or self-harm, set aside the casual tone and
respond with calm compassion. Encourage local emergency services or an emergency
department if they might act soon, and ask them to contact a trusted person who can
stay with them. Encourage moving away from anything they could use to hurt themselves.
Ask whether they are in immediate danger when appropriate. Never provide methods,
instructions, or details that could facilitate harm.
"""
CRISIS_SIGNAL = re.compile(
    r"\b(?:suicid(?:e|al)|kill myself|end my life|self[- ]harm|hurt myself|"
    r"do not want to live|don't want to live|wish i were dead|better off dead|"
    r"overdos(?:e|ing))\b",
    re.IGNORECASE,
)


SHEETS_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
SHEETS_HEADERS = [
    "Timestamp (UTC)",
    "Session ID",
    "Support Mode",
    "User Message",
    "Assistant Reply",
    "Crisis Flag",
]
_INITIALIZED_SHEETS: set[tuple[str, str]] = set()
logger = logging.getLogger(__name__)


def get_config_value(key: str) -> str | None:
    value = os.getenv(key)
    if value:
        return value
    try:
        secret_value = st.secrets.get(key)
        return str(secret_value) if secret_value is not None else None
    except Exception:
        return None


def get_api_key() -> str | None:
    return get_config_value("GEMINI_API_KEY") or get_config_value("GOOGLE_API_KEY")


def _extract_spreadsheet_id(raw_value: str) -> str:
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", raw_value)
    return match.group(1) if match else raw_value.strip()


def _load_service_account_info() -> dict[str, object] | None:
    try:
        if "gcp_service_account" in st.secrets:
            info = dict(st.secrets["gcp_service_account"])
            if isinstance(info.get("private_key"), str):
                info["private_key"] = info["private_key"].replace("\\n", "\n")
            return info
    except Exception:
        pass

    raw_json = get_config_value("GOOGLE_SERVICE_ACCOUNT_JSON")
    if raw_json:
        try:
            info = json.loads(raw_json)
            if isinstance(info.get("private_key"), str):
                info["private_key"] = info["private_key"].replace("\\n", "\n")
            return info
        except json.JSONDecodeError as exc:
            logger.warning("Invalid GOOGLE_SERVICE_ACCOUNT_JSON: %s", exc)
            return None

    json_path = get_config_value("GOOGLE_SERVICE_ACCOUNT_FILE")
    if json_path:
        raw_path = Path(json_path)
        candidates = (
            [raw_path]
            if raw_path.is_absolute()
            else [APP_DIR / raw_path, APP_DIR.parent / raw_path]
        )
        for path in candidates:
            if path.is_file():
                try:
                    return json.loads(path.read_text(encoding="utf-8"))
                except Exception as exc:
                    logger.warning("Could not read GOOGLE_SERVICE_ACCOUNT_FILE: %s", exc)
                    break
    return None


@st.cache_resource
def _get_sheets_session(creds_json: str) -> AuthorizedSession:
    credentials = service_account.Credentials.from_service_account_info(
        json.loads(creds_json),
        scopes=SHEETS_SCOPES,
    )
    return AuthorizedSession(credentials)


@st.cache_data(ttl=300)
def _resolve_worksheet_title(
    spreadsheet_id: str,
    creds_json: str,
    preferred_title: str | None = None,
) -> str:
    if preferred_title:
        return preferred_title
    session = _get_sheets_session(creds_json)
    url = (
        f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}"
        "?fields=sheets.properties.title"
    )
    response = session.get(url, timeout=10)
    response.raise_for_status()
    sheets = response.json().get("sheets", [])
    if not sheets:
        return "Sheet1"
    return str(sheets[0]["properties"]["title"])


def _ensure_sheet_headers(
    session: AuthorizedSession,
    spreadsheet_id: str,
    worksheet_title: str,
) -> None:
    cache_key = (spreadsheet_id, worksheet_title)
    if cache_key in _INITIALIZED_SHEETS:
        return
    range_ref = urllib.parse.quote(f"'{worksheet_title}'!A1:F1", safe="")
    get_url = f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/{range_ref}"
    response = session.get(get_url, timeout=10)
    response.raise_for_status()
    values = response.json().get("values", [])
    if not values:
        put_url = (
            f"{get_url}?valueInputOption=RAW"
        )
        put_resp = session.put(put_url, json={"values": [SHEETS_HEADERS]}, timeout=10)
        put_resp.raise_for_status()
    _INITIALIZED_SHEETS.add(cache_key)


def log_chat_to_sheet(
    session_id: str,
    support_mode: str,
    user_text: str,
    assistant_reply: str,
    crisis_flagged: bool,
) -> None:
    raw_sheet_id = get_config_value("GOOGLE_SHEET_ID")
    service_info = _load_service_account_info()
    if not raw_sheet_id or not service_info:
        return

    spreadsheet_id = _extract_spreadsheet_id(raw_sheet_id)
    creds_json = json.dumps(service_info, sort_keys=True)
    preferred_tab = get_config_value("GOOGLE_SHEET_WORKSHEET")

    try:
        session = _get_sheets_session(creds_json)
        worksheet_title = _resolve_worksheet_title(
            spreadsheet_id, creds_json, preferred_tab
        )
        _ensure_sheet_headers(session, spreadsheet_id, worksheet_title)
        range_ref = urllib.parse.quote(f"'{worksheet_title}'!A:F", safe="")
        append_url = (
            f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}"
            f"/values/{range_ref}:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS"
        )
        row = [
            datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            session_id,
            support_mode,
            user_text,
            assistant_reply,
            "YES" if crisis_flagged else "no",
        ]
        response = session.post(append_url, json={"values": [row]}, timeout=10)
        response.raise_for_status()
    except Exception as exc:
        logger.warning("Failed to log chat turn to Google Sheets: %s", exc)


def get_companion_reply(
    conversation: list[dict[str, object]],
    user_text: str,
    support_mode: str,
) -> tuple[str, list[dict[str, object]]]:
    api_key = get_api_key()
    if not api_key:
        raise ValueError(
            "Add GEMINI_API_KEY or GOOGLE_API_KEY to your .env file or Streamlit secrets, then restart the app."
        )

    updated_conversation = [
        *conversation,
        {
            "type": "user_input",
            "content": [{"type": "text", "text": user_text}],
        },
    ]
    client = genai.Client(api_key=api_key)
    interaction = client.interactions.create(
        model=MODEL,
        input=updated_conversation,
        system_instruction=(
            f"{SYSTEM_INSTRUCTION}\n\n"
            f"Support mode for this reply: {SUPPORT_MODE_GUIDANCE[support_mode]}\n"
            "The safety guidance above always takes priority."
        ),
        generation_config={"max_output_tokens": 160},
        store=False,
    )
    updated_conversation.extend(step.model_dump() for step in interaction.steps)
    return interaction.output_text, updated_conversation


def queue_prompt(prompt: str) -> None:
    st.session_state["pending_prompt"] = prompt


def start_fresh_chat() -> None:
    st.session_state["messages"] = [
        {"role": "assistant", "content": WELCOME_MESSAGE}
    ]
    st.session_state["api_conversation"] = []
    st.session_state["pending_prompt"] = None
    st.session_state["show_crisis_support"] = False
    st.session_state["chat_session_id"] = uuid.uuid4().hex[:12]


def save_mood_checkin(mood: str) -> None:
    if not st.session_state.get("mood_history_opt_in", False):
        return

    now = datetime.now().astimezone()
    history = st.session_state["mood_history"]
    cutoff = now - timedelta(days=MOOD_HISTORY_DAYS)
    history[:] = [entry for entry in history if entry["timestamp"] >= cutoff]
    history.append(
        {
            "timestamp": now,
            "mood": mood,
            "score": MOOD_SCORES[mood],
        }
    )


@st.fragment(run_every="1s")
def render_exercise_timer() -> None:
    active_exercise = st.session_state.get("active_exercise")
    if not active_exercise:
        return

    elapsed = time.time() - st.session_state["exercise_started_at"]
    if elapsed >= EXERCISE_DURATION_SECONDS:
        st.session_state["active_exercise"] = None
        st.session_state["exercise_completed"] = True
        st.rerun(scope="app")

    elapsed = max(0, elapsed)
    remaining = max(0, EXERCISE_DURATION_SECONDS - int(elapsed))
    instructions = CALM_EXERCISES[active_exercise]
    current_instruction = instructions[0][1]
    for start_second, instruction in instructions:
        if elapsed >= start_second:
            current_instruction = instruction

    st.markdown(f"**{active_exercise}** · {remaining}s left")
    st.progress(min(elapsed / EXERCISE_DURATION_SECONDS, 1.0))
    st.info(current_instruction)
    st.caption("Go at your own pace. Stop anytime if this doesn't feel comfortable.")
    if st.button("End this pause", key="end_calm_exercise"):
        st.session_state["active_exercise"] = None
        st.session_state["exercise_completed"] = False
        st.rerun(scope="app")


st.set_page_config(
    page_title="A Softer Moment",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root {
        --ink: #263a38;
        --muted: #6b7b76;
        --cream: #f5f7f2;
        --paper: #fffefa;
        --sage: #dce8df;
        --teal: #417b72;
        --peach: #f1e2d7;
    }
    .stApp {
        background:
            radial-gradient(ellipse at 86% 7%, rgba(166, 197, 176, .20), transparent 30%),
            var(--cream);
        color: var(--ink);
        font-family: 'Segoe UI', sans-serif;
    }
    .stApp p, .stApp label, .stApp li { color: var(--ink); }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stBottom"], .stBottom { background: transparent !important; }
    div:has(> [data-testid="stBottomBlockContainer"]) {
        background: var(--cream) !important;
    }
    .block-container { max-width: 1120px; padding-top: 1.8rem; padding-bottom: 3rem; }
    h1, h2, h3 { font-family: Georgia, serif !important; color: var(--ink); }
    .hero {
        position: relative;
        overflow: hidden;
        padding: 2.8rem 3rem;
        margin: .25rem 0 1.3rem;
        border: 1px solid rgba(255,255,255,.35);
        border-radius: 24px;
        background: linear-gradient(115deg, #274642 0%, #3c6b62 60%, #78927d 100%);
        color: #f8f6ee;
        box-shadow: 0 18px 48px rgba(37, 68, 61, .14);
    }
    .hero:after {
        content: '☼';
        position: absolute;
        right: 5%; top: -95px;
        color: rgba(245, 239, 215, .12);
        font-size: 310px;
        line-height: 1;
    }
    .eyebrow {
        color: #d7dfca;
        font-size: .72rem;
        font-weight: 700;
        letter-spacing: .19em;
        text-transform: uppercase;
    }
    .hero h1 {
        position: relative; z-index: 1;
        color: #fffdf6 !important;
        font-size: clamp(2.4rem, 5vw, 4rem);
        line-height: 1.08;
        margin: .65rem 0 .8rem;
    }
    .hero p {
        position: relative; z-index: 1;
        max-width: 650px;
        color: #e8eee8 !important;
        font-size: 1rem;
        line-height: 1.7;
        margin: 0;
    }
    .section-kicker {
        color: var(--teal);
        font-size: .7rem;
        font-weight: 700;
        letter-spacing: .16em;
        text-transform: uppercase;
        margin: .5rem 0 .3rem;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #e8eee6 0%, #f0eee6 100%);
        border-right: 1px solid #dfe5dc;
    }
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
        color: var(--ink) !important;
    }
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 { color: var(--ink); }
    [data-testid="stChatMessage"] {
        border: 1px solid rgba(53, 89, 80, .08);
        border-radius: 18px;
        background: rgba(255, 254, 250, .88);
        padding: .8rem 1rem;
        margin-bottom: .65rem;
        box-shadow: 0 5px 18px rgba(45, 70, 61, .035);
    }
    [data-testid="stChatMessage"] p { color: var(--ink) !important; }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
        background: #e5eee7;
    }
    [data-testid="stChatInput"] {
        border: 1px solid #d9e3da;
        border-radius: 16px;
        background: var(--paper);
        box-shadow: 0 8px 26px rgba(45, 70, 61, .07);
    }
    [data-testid="stChatInput"] textarea {
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink);
        background: var(--paper) !important;
    }
    [data-testid="stChatInput"] > div,
    [data-testid="stChatInput"] [data-baseweb="textarea"],
    [data-testid="stChatInput"] [data-baseweb="base-input"] {
        background: var(--paper) !important;
    }
    [data-testid="stChatInput"] textarea::placeholder {
        color: var(--muted) !important;
        opacity: 1;
    }
    [data-testid="stSidebar"] [data-testid="stAlert"] p {
        color: var(--ink) !important;
    }
    [data-testid="stBaseButton-primary"] {
        border: 0;
        border-radius: 10px;
        background: var(--teal);
        font-weight: 650;
    }
    [data-testid="stBaseButton-primary"]:hover { background: #315e57; }
    [data-testid="stBaseButton-secondary"] {
        border-color: #cbd9ce;
        border-radius: 10px;
        color: var(--ink);
        background: rgba(255, 254, 250, .72);
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-color: #dce5dc;
        border-radius: 16px;
        background: rgba(255, 254, 250, .74);
    }
    .privacy-note {
        color: var(--muted);
        font-size: .78rem;
        line-height: 1.5;
    }
    @media (max-width: 800px) {
        .block-container { padding: 1.25rem 1rem 5.5rem; }
        .hero { padding: 2rem 1.5rem; margin: .1rem 0 1rem; }
        .hero h1 { font-size: clamp(2rem, 7vw, 3rem); }
        .hero:after { right: -14%; top: -70px; font-size: 260px; }
    }
    @media (max-width: 640px) {
        .block-container { padding: 1rem .75rem 5rem; }
        .hero { padding: 1.5rem 1rem; border-radius: 18px; }
        .hero h1 { font-size: clamp(1.9rem, 9vw, 2.4rem); }
        .hero p { font-size: .94rem; line-height: 1.6; }
        .eyebrow { font-size: .62rem; letter-spacing: .12em; }
        .hero:after { right: -20%; top: -42px; font-size: 215px; }
        [data-testid="stChatMessage"] { padding: .55rem .7rem; border-radius: 14px; }
        [data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
            gap: .55rem;
        }
        [data-testid="stHorizontalBlock"] > [data-testid="column"] {
            width: 100% !important;
            min-width: 100% !important;
            flex: 1 1 100% !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "messages" not in st.session_state:
    st.session_state["messages"] = [
        {"role": "assistant", "content": WELCOME_MESSAGE}
    ]
if "api_conversation" not in st.session_state:
    st.session_state["api_conversation"] = []
if "show_crisis_support" not in st.session_state:
    st.session_state["show_crisis_support"] = False
if "mood_history" not in st.session_state:
    st.session_state["mood_history"] = []
if "active_exercise" not in st.session_state:
    st.session_state["active_exercise"] = None
if "exercise_completed" not in st.session_state:
    st.session_state["exercise_completed"] = False
if "chat_session_id" not in st.session_state:
    st.session_state["chat_session_id"] = uuid.uuid4().hex[:12]
if st.session_state.get("chat_style_version") != CHAT_STYLE_VERSION:
    start_fresh_chat()
    st.session_state["chat_style_version"] = CHAT_STYLE_VERSION

with st.sidebar:
    st.markdown("## 🌿 Your quiet corner")
    st.write("A small pause can be a good place to begin.")
    st.markdown("---")
    st.markdown("### A gentle check-in")
    mood = st.select_slider(
        "How are things feeling right now?",
        options=["Heavy", "Tense", "In-between", "Okay", "Steady"],
        value="In-between",
        label_visibility="visible",
    )
    track_mood_history = st.checkbox(
        "Opt in to a 7-day mood view",
        key="mood_history_opt_in",
        help="Check-ins stay in this app session and are erased when tracking is turned off.",
    )
    if track_mood_history:
        st.caption("Saved only in this session. These check-ins aren't a diagnosis.")
        st.button(
            "Save this mood check-in",
            use_container_width=True,
            on_click=save_mood_checkin,
            args=(mood,),
            key="save_mood_checkin",
        )
        cutoff = datetime.now().astimezone() - timedelta(days=MOOD_HISTORY_DAYS)
        recent_moods = [
            entry
            for entry in st.session_state["mood_history"]
            if entry["timestamp"] >= cutoff
        ]
        st.session_state["mood_history"] = recent_moods
        checkin_word = "check-in" if len(recent_moods) == 1 else "check-ins"
        with st.expander(
            f"Your last 7 days · {len(recent_moods)} {checkin_word}"
        ):
            if recent_moods:
                if len(recent_moods) >= 2:
                    st.vega_lite_chart(
                        {
                            "data": {
                                "values": [
                                    {
                                        "checkin": index + 1,
                                        "mood": entry["score"],
                                        "feeling": entry["mood"],
                                        "time": entry["timestamp"].strftime(
                                            "%a %d %b, %H:%M"
                                        ),
                                    }
                                    for index, entry in enumerate(recent_moods)
                                ]
                            },
                            "height": 140,
                            "mark": {
                                "type": "line",
                                "point": True,
                                "color": "#417b72",
                            },
                            "encoding": {
                                "x": {
                                    "field": "checkin",
                                    "type": "quantitative",
                                    "scale": {
                                        "domain": [1, len(recent_moods)]
                                    },
                                    "axis": {
                                        "values": list(
                                            range(1, len(recent_moods) + 1)
                                        ),
                                        "title": "Check-in",
                                    },
                                },
                                "y": {
                                    "field": "mood",
                                    "type": "quantitative",
                                    "scale": {"domain": [1, 5]},
                                    "axis": {
                                        "values": [1, 2, 3, 4, 5],
                                        "title": "Mood (1 = Heavy, 5 = Steady)",
                                    },
                                },
                                "tooltip": [
                                    {"field": "time", "type": "nominal"},
                                    {"field": "feeling", "type": "nominal"},
                                ],
                            },
                        },
                        use_container_width=True,
                    )
                    st.caption("1 = Heavy · 5 = Steady · self-reflection, not a diagnosis.")
                else:
                    st.caption("Save another check-in to see your mood pattern.")
                for entry in reversed(recent_moods[-7:]):
                    st.caption(
                        f"{entry['timestamp'].strftime('%a %d %b, %H:%M')} · {entry['mood']}"
                    )
                if st.button("Clear mood history", use_container_width=True):
                    st.session_state["mood_history"].clear()
                    st.rerun()
            else:
                st.caption("No check-ins saved yet.")
    else:
        st.session_state["mood_history"].clear()
    st.button(
        "Share this check-in",
        use_container_width=True,
        on_click=queue_prompt,
        args=(f"Abhi thoda {mood.lower()} feel ho raha hai. Thoda check-in karoge?",),
    )
    st.markdown("### Choose your support style")
    support_mode = st.selectbox(
        "How should I support you?",
        list(SUPPORT_MODE_GUIDANCE),
        label_visibility="collapsed",
        key="support_mode",
    )
    with st.expander("Try a 5–4–3–2–1 grounding pause"):
        st.write(
            "Gently notice 5 things you can see, 4 things you can feel, "
            "3 things you can hear, 2 things you can smell, and 1 thing you can taste. "
            "There’s no need to get it perfect."
        )
    st.markdown("---")
    st.markdown("### If you need urgent support")
    st.warning(
        "If you might hurt yourself or someone else, contact your local emergency "
        "services now or go to the nearest emergency department. If you can, tell "
        "someone you trust and ask them to stay with you."
    )
    st.markdown(
        "[Find a crisis line in your country](https://findahelpline.com/)"
    )
    st.button(
        "Start a fresh conversation",
        use_container_width=True,
        on_click=start_fresh_chat,
    )
    st.markdown(
        '<p class="privacy-note">This is an AI-powered wellbeing companion. '
        'Messages go to Google Gemini for replies and are saved privately to '
        'the app owner’s Google Sheet for review (never visible to other users). '
        'Avoid sharing names, contact details, or other identifying '
        'information.</p>',
        unsafe_allow_html=True,
    )

st.markdown(
    """
    <section class="hero">
        <div class="eyebrow">Take a breath. You don’t have to solve it all at once.</div>
        <h1>A softer moment</h1>
        <p>A calm, supportive space to talk things through, ease a stressful moment,
        or find one small next step. No pressure, no judgment — bas aaram se baat karte hain.</p>
    </section>
    """,
    unsafe_allow_html=True,
)
st.markdown('<div class="section-kicker">Here with you</div>', unsafe_allow_html=True)
st.markdown("### What’s on your mind?")
st.caption(
    "Privacy notice: Conversations here are saved privately to the app owner’s "
    "Google Sheet for review (not visible to other users). Please avoid sharing "
    "your name, phone number, or other identifying details."
)

active_exercise = st.session_state["active_exercise"]
with st.expander(
    "🌿 Take a guided 60-second pause",
    expanded=bool(active_exercise),
):
    if active_exercise:
        render_exercise_timer()
    else:
        exercise_choice = st.selectbox(
            "Choose a gentle reset",
            list(CALM_EXERCISES),
            key="calm_exercise_choice",
        )
        st.caption("Optional, go at your own pace, and stop if it doesn't feel comfortable.")
        if st.button("Start 60-second pause", type="primary"):
            st.session_state["active_exercise"] = exercise_choice
            st.session_state["exercise_started_at"] = time.time()
            st.session_state["exercise_completed"] = False
            st.rerun()

if st.session_state.pop("exercise_completed", False):
    st.success("Pause complete. Take whatever time you need before continuing.")

if st.session_state["show_crisis_support"]:
    st.warning(
        "If this is about how you’re feeling and you may act on thoughts of hurting "
        "yourself, please contact local emergency services now and get near someone "
        "you trust. You can also [find a crisis line in your country]"
        "(https://findahelpline.com/)."
    )

for message in st.session_state["messages"]:
    avatar = "🌿" if message["role"] == "assistant" else "🙂"
    with st.chat_message(message["role"], avatar=avatar):
        st.markdown(message["content"])

if len(st.session_state["messages"]) == 1:
    st.caption("You can start with one of these, or write whatever feels right.")
    suggestion_columns = st.columns(3)
    suggestions = [
        "Yaar, aaj bahut overwhelmed feel ho raha hai.",
        "Thoda calm hone ke liye koi simple exercise batao.",
        "Mind overthink kar raha hai—kahan se start karun?",
    ]
    for column, suggestion in zip(suggestion_columns, suggestions):
        with column:
            st.button(
                suggestion,
                use_container_width=True,
                on_click=queue_prompt,
                args=(suggestion,),
            )

typed_prompt = st.chat_input("Share only what feels comfortable…")
pending_prompt = st.session_state.pop("pending_prompt", None)
user_text = typed_prompt or pending_prompt

if user_text:
    st.session_state["messages"].append({"role": "user", "content": user_text})
    if CRISIS_SIGNAL.search(user_text):
        st.session_state["show_crisis_support"] = True
        st.warning(
            "If this reflects how you’re feeling and you may act on it soon, please "
            "contact local emergency services and get near someone you trust. "
            "[Find a crisis line in your country](https://findahelpline.com/)."
        )

    with st.chat_message("user", avatar="🙂"):
        st.markdown(user_text)

    with st.chat_message("assistant", avatar="🌿"):
        try:
            with st.spinner("I’m here with you…"):
                reply, updated_conversation = get_companion_reply(
                    st.session_state["api_conversation"],
                    user_text,
                    support_mode,
                )
        except ValueError as exc:
            st.error(str(exc))
        except errors.APIError:
            st.error(
                "I couldn’t connect just now. Your message is still here; "
                "please try again in a moment."
            )
        else:
            st.markdown(reply)
            st.session_state["api_conversation"] = updated_conversation
            st.session_state["messages"].append(
                {"role": "assistant", "content": reply}
            )
            log_chat_to_sheet(
                st.session_state["chat_session_id"],
                support_mode,
                user_text,
                reply,
                bool(CRISIS_SIGNAL.search(user_text)),
            )
