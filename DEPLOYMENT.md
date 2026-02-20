# Deployment Guide — Render

This guide explains how to deploy the **DeepShield** platform to Render.

## 1. Prepare your Repository
Ensure your project structure looks like this:
```
Breakpoint/
├── Backend/
│   ├── main.py
│   ├── requirements.txt
│   └── ...
├── Frontend/
│   ├── index.html
│   └── ...
```

## 2. Render Configuration (Step-by-Step)

### Phase A: The Database (Permanent Data)
1.  On Render, click **+ New** and select **PostgreSQL**.
2.  **Name**: `deepshield-db`
3.  Click **Create Database**.
4.  Once created, find the **Internal Database URL** (or External if you want to connect from your local PC). **Copy this URL.**

### Phase B: The Web Service (App)
1.  Click **+ New** and select **Web Service**.
2.  Connect your repository.
3.  **Root Directory**: Leave empty.
4.  **Runtime**: `Python`
5.  **Build Command**: `pip install -r Backend/requirements.txt`
6.  **Start Command**: `uvicorn Backend.main:app --host 0.0.0.0 --port $PORT`

## 3. Environment Variables
In the **Environment** tab of your Web Service, add these two:
-   `DATABASE_URL`: (Paste the Internal Database URL from Phase A here)
-   `HF_API_TOKEN`: Your Hugging Face Token (e.g., `hf_...`)

## 4. Important Notes
-   **Static Files**: The backend is configured to automatically serve the `Frontend` folder.
-   **Database**: This app uses SQLite (`deepguard.db`). On Render's free tier, this file is **ephemeral**, meaning your data will be cleared whenever the server restarts or you redeploy. 
-   **Storage**: Uploaded images/videos are also ephemeral. For permanent storage, consider attaching a Render Blueprints **Disk** or using AWS S3.

---
**Need help?** Ask your AI assistant for further adjustments!
