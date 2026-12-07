# The Chef's Table (Food Chef)

An AI-powered recipe generator built with Streamlit and Google Gemini (`google-genai`). Cook with pantry ingredients or explore chef-loved classics with dietary preferences and allergy filters.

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
6. Click **Deploy**.
