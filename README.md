# Gemini AI Apps — The Chef's Table & A Softer Moment

Two Streamlit applications powered by Google Gemini (`google-genai`), packaged together in one repository so you can deploy them as **one unified app** or as **two separate apps**:

1. **The Chef's Table (`food_chef/streamlit_app.py`)** — AI recipe generator with pantry ingredients, classic dishes, cuisine selection, dietary preferences (including Jain, Vegan, Gluten-free), and allergy filters.
2. **A Softer Moment (`wellness_chat/streamlit_app.py`)** — Hinglish-friendly wellbeing chat companion with support modes, optional 7-day session mood check-ins, and 60-second guided grounding exercises.

---

## Run Locally

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Create a `.env` file in the repo root (see `.env.example`) and add your Gemini API key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
3. Run the unified launcher (both apps in one interface):
   ```bash
   streamlit run app.py
   ```
   Or run each app individually:
   ```bash
   streamlit run food_chef/streamlit_app.py
   streamlit run wellness_chat/streamlit_app.py
   ```

---

## Free Live Deployment (Streamlit Community Cloud)

Deploy for free at [share.streamlit.io](https://share.streamlit.io/) directly from this GitHub repository:

### Option A: Deploy Both Apps Together (1 Live URL)
1. Go to [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub.
2. Click **Create app** → **Deploy a public app from GitHub**.
3. Choose:
   - **Repository:** `PratyushPoddar07/api_project`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Open **Advanced settings…** → **Secrets** and add (see `.streamlit/secrets.toml.example`):
   ```toml
   GEMINI_API_KEY = "your_gemini_api_key_here"
   ```
5. *(Optional — Private Google Sheet logging for Wellness Chat)*:
   - Create a **private** Google Sheet (keep access **Restricted** to only your Google account).
   - Enable the **Google Sheets API** in [Google Cloud Console](https://console.cloud.google.com/), create a **Service Account**, and download its JSON key.
   - Share your private Google Sheet **only** with the Service Account's `client_email` (as **Editor**).
   - Add `GOOGLE_SHEET_ID` and the `[gcp_service_account]` fields from the JSON key into Streamlit **Secrets** (see `.streamlit/secrets.toml.example`).
6. Click **Deploy**.

### Option B: Deploy Each App Separately (2 Live URLs from This Same Repo)
Follow the same steps twice, using:
- **Main file path (Food Chef):** `food_chef/streamlit_app.py`
- **Main file path (Wellness Chat):** `wellness_chat/streamlit_app.py`
