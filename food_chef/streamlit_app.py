import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import errors


APP_DIR = Path(__file__).resolve().parent
load_dotenv(APP_DIR / ".env")
load_dotenv(APP_DIR.parent / ".env")

MODEL = "gemini-3.5-flash-lite"
CLASSIC_RECIPES = {
    "Butter chicken · India": "Butter chicken",
    "Margherita pizza · Italy": "Margherita pizza",
    "Pad Thai · Thailand": "Pad Thai",
    "Masala dosa · South India": "Masala dosa",
    "French onion soup · France": "French onion soup",
    "Sushi rolls · Japan": "Sushi rolls",
    "Tacos al pastor · Mexico": "Tacos al pastor",
    "Tiramisu · Italy": "Tiramisu",
}


def get_api_key() -> str | None:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if api_key:
        return api_key
    try:
        return st.secrets.get("GEMINI_API_KEY") or st.secrets.get("GOOGLE_API_KEY")
    except Exception:
        return None


def generate_recipe(
    ingredients: list[str],
    cuisine: str,
    diet: str,
    servings: int,
    avoid: list[str],
    classic_recipe: str | None = None,
) -> str:
    api_key = get_api_key()
    if not api_key:
        raise ValueError(
            "Set GEMINI_API_KEY or GOOGLE_API_KEY in your .env file or Streamlit secrets to generate recipes."
        )

    avoid_text = ", ".join(avoid) if avoid else "None"
    recipe_request = (
        f"Create a recognizable, well-balanced recipe for {classic_recipe}."
        if classic_recipe
        else f"Create one practical recipe using these ingredients: {', '.join(ingredients)}."
    )
    prompt = f"""
{recipe_request}
Cuisine: {cuisine}
Dietary preference: {diet}
Servings: {servings}
Ingredients to avoid (including possible derivatives): {avoid_text}

Respect the dietary preference and avoid list. For Jain recipes, do not use root
vegetables, onion, or garlic. For classic recipes, preserve the dish's character
while adapting ingredients as needed. For pantry recipes, use only a few additional
common ingredients if needed. Format the answer in Markdown with a recipe title,
prep/cook time, ingredients with quantities, and numbered cooking steps. Mention
any dietary substitutions.
"""
    client = genai.Client(api_key=api_key)
    interaction = client.interactions.create(model=MODEL, input=prompt)
    return interaction.output_text


st.set_page_config(page_title="The Chef's Table", page_icon="🍽️", layout="wide")
st.markdown(
    """
    <style>
    :root {
        --ink: #20271f;
        --muted: #77796e;
        --cream: #f7f5ef;
        --paper: #fffefa;
        --copper: #a9633e;
        --sage: #e8ebe2;
    }
    .stApp {
        background:
            radial-gradient(ellipse at 86% 4%, rgba(196, 159, 111, .14), transparent 30%),
            var(--cream);
        color: var(--ink);
        font-family: 'Segoe UI', sans-serif;
    }
    [data-testid="stHeader"] { background: transparent; }
    .block-container { max-width: 1080px; padding-top: 2rem; padding-bottom: 4rem; }
    h1, h2, h3, .serif { font-family: Georgia, serif !important; color: var(--ink); }
    .hero {
        position: relative;
        overflow: hidden;
        padding: 3.2rem 3.4rem;
        margin: .4rem 0 1.8rem;
        border-radius: 22px;
        background: linear-gradient(118deg, #1d2922 0%, #263b30 64%, #42513a 100%);
        color: #fffaf0;
        box-shadow: 0 20px 50px rgba(34, 43, 34, .13);
    }
    .hero:after {
        content: '✳';
        position: absolute;
        right: 4%; top: -88px;
        color: rgba(232, 209, 166, .13);
        font-size: 340px;
        line-height: 1;
    }
    .eyebrow {
        color: #d7ad81;
        font-size: .73rem;
        font-weight: 700;
        letter-spacing: .2em;
        text-transform: uppercase;
    }
    .hero h1 {
        position: relative; z-index: 1;
        color: #fffaf0 !important;
        font-size: clamp(2.5rem, 5vw, 4.2rem);
        line-height: 1.08;
        margin: .7rem 0 .85rem;
    }
    .hero p {
        position: relative; z-index: 1;
        max-width: 580px;
        color: #e3e5dc;
        font-size: 1.02rem;
        line-height: 1.7;
        margin: 0;
    }
    .section-kicker {
        color: var(--copper);
        font-size: .72rem;
        font-weight: 700;
        letter-spacing: .16em;
        text-transform: uppercase;
        margin: .35rem 0 .25rem;
    }
    .stRadio > label, .stTextArea label, .stSelectbox label,
    .stTextInput label, .stNumberInput label { color: var(--ink) !important; font-weight: 600; }
    .stRadio [data-testid="stMarkdownContainer"] p { color: var(--ink) !important; }
    input[type="radio"] { accent-color: var(--copper); }
    [data-baseweb="select"] > div,
    [data-baseweb="input"] > div,
    [data-baseweb="textarea"] > div {
        border-color: #ded9cd;
        background-color: #fbfaf6;
        color: var(--ink);
    }
    [data-baseweb="select"] [role="combobox"],
    [data-baseweb="input"] input,
    [data-baseweb="textarea"] textarea { color: var(--ink) !important; }
    [data-testid="stForm"] {
        padding: 1.5rem 1.7rem 1.2rem;
        border: 1px solid #e8e4d9;
        border-radius: 18px;
        background: rgba(255, 254, 250, .88);
        box-shadow: 0 8px 26px rgba(49, 48, 36, .045);
    }
    [data-testid="stBaseButton-primary"] {
        min-height: 3rem;
        border: 0;
        border-radius: 9px;
        background: var(--copper);
        font-weight: 700;
        letter-spacing: .02em;
    }
    [data-testid="stBaseButton-primary"]:hover { background: #8d4e30; }
    [data-testid="stMarkdownContainer"] a { color: var(--copper); }
    .menu-note {
        padding: .8rem 1rem;
        border-left: 3px solid #b8754e;
        border-radius: 0 8px 8px 0;
        background: #f0eee6;
        color: #55594f;
        font-size: .91rem;
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-color: #e8e4d9;
        border-radius: 18px;
        background: var(--paper);
    }
    @media (max-width: 640px) {
        .hero { padding: 2.2rem 1.5rem; }
        [data-testid="stForm"] { padding: 1rem; }
        .recipe-card { padding: 1.2rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <section class="hero">
        <div class="eyebrow">A little inspiration from the chef</div>
        <h1>The Chef’s Table</h1>
        <p>Thoughtful recipes, made around your ingredients, your tastes, and the
        classics worth coming back to.</p>
    </section>
    """,
    unsafe_allow_html=True,
)

st.markdown('<div class="section-kicker">Your kitchen, your menu</div>', unsafe_allow_html=True)
st.markdown("### What shall we cook today?")

mode = st.radio(
    "Choose your experience",
    ["Cook with my ingredients", "Explore famous classics"],
    horizontal=True,
)

with st.form("recipe_form"):
    classic_recipe = None
    ingredients_text = ""
    if mode == "Explore famous classics":
        classic_label = st.selectbox("Choose a chef-loved classic", list(CLASSIC_RECIPES))
        classic_recipe = CLASSIC_RECIPES[classic_label]
        st.markdown(
            f'<div class="menu-note">Tonight’s inspiration: <strong>{classic_recipe}</strong> — '
            "a timeless favorite, prepared your way.</div>",
            unsafe_allow_html=True,
        )
    else:
        ingredients_text = st.text_area(
            "What’s in your pantry?",
            placeholder="For example: tomatoes, lentils, onion, cumin, rice",
            help="Separate ingredients with commas.",
        )

    cuisine_col, diet_col = st.columns(2)
    with cuisine_col:
        cuisine = st.selectbox(
            "Cuisine",
            ["Any", "Indian", "Italian", "Mexican", "Chinese", "Mediterranean", "Other"],
        )
    with diet_col:
        diet = st.selectbox(
            "Dietary preference",
            ["Any", "Vegetarian", "Vegan", "Jain", "Pescatarian", "Gluten-free", "Dairy-free"],
        )

    servings_col, avoid_col = st.columns([1, 2])
    with servings_col:
        servings = st.number_input("Servings", min_value=1, max_value=12, value=2)
    with avoid_col:
        avoid_text = st.text_input(
            "Allergies or ingredients to avoid",
            placeholder="Optional; e.g. peanuts, dairy",
        )

    submitted = st.form_submit_button("✦  Create my recipe", type="primary", use_container_width=True)

if submitted:
    ingredients = [item.strip() for item in ingredients_text.split(",") if item.strip()]
    avoid = [item.strip() for item in avoid_text.split(",") if item.strip()]

    if not ingredients and not classic_recipe:
        st.warning("Add at least one ingredient to get started.")
    else:
        st.session_state.pop("generated_recipe", None)
        try:
            with st.spinner("Creating your recipe..."):
                recipe = generate_recipe(
                    ingredients,
                    cuisine,
                    diet,
                    int(servings),
                    avoid,
                    classic_recipe=classic_recipe,
                )
        except ValueError as exc:
            st.error(str(exc))
        except errors.APIError:
            st.error("The chef couldn’t complete that request. Check your API key and try again.")
        else:
            st.session_state["generated_recipe"] = recipe

if st.session_state.get("generated_recipe"):
    st.markdown('<div class="section-kicker">Fresh from the kitchen</div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(st.session_state["generated_recipe"])
    st.download_button(
        "Download recipe",
        data=st.session_state["generated_recipe"],
        file_name="chefs-table-recipe.md",
        mime="text/markdown",
    )
