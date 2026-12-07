# A Softer Moment (Wellness Chat)

A calm, Hinglish-friendly wellbeing chat companion built with Streamlit and Google Gemini (`google-genai`), featuring support modes, optional session mood check-ins, and 60-second guided grounding pauses.

## Run Locally

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Create a `.env` file from `.env.example` and add your Gemini API key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
3. Start the app:
   ```bash
   streamlit run streamlit_app.py
   ```

## Free Deployment (Streamlit Community Cloud)

1. Push this repository to GitHub.
2. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) with your GitHub account.
3. Click **Create app** -> **Deploy a public app from GitHub**.
4. Select this repository, branch `main`, and main file path `streamlit_app.py`.
5. Open **Advanced settings...** -> **Secrets** and add:
   ```toml
   GEMINI_API_KEY = "your_gemini_api_key_here"
   ```
6. *(Optional — Private Google Sheet logging visible only to you)*:
   - Create a **private** Google Sheet (leave sharing **Restricted** so only you can view it).
   - In [Google Cloud Console](https://console.cloud.google.com/), enable the **Google Sheets API**, create a **Service Account**, and create a JSON key.
   - Share that Google Sheet **only** with the Service Account's `client_email` (Editor).
   - Add `GOOGLE_SHEET_ID` (the sheet URL or ID) and `[gcp_service_account]` from the JSON key to Streamlit **Secrets** (see `../.streamlit/secrets.toml.example`).
7. Click **Deploy**.
