# ════════════════════════════════════════════════════════════════
#  Market Intelligence Agent — Quick Start Guide
# ════════════════════════════════════════════════════════════════

## Prerequisites
- Python 3.10+
- Node.js 18+
- A free Groq API key: https://console.groq.com

## 1 — Backend Setup

```powershell
# Navigate to backend
cd backend

# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Add your Groq API key to .env
# Open backend/.env and replace: your_groq_api_key_here

# Start the FastAPI server
uvicorn app.main:app --reload --port 8000
```

The API will be live at: http://localhost:8000
API docs (Swagger UI): http://localhost:8000/docs

## 2 — Frontend Setup

Open a second terminal:

```powershell
cd frontend
npm install          # only needed once
npm run dev
```

The dashboard will open at: http://localhost:5173

## 3 — Usage

1. Open http://localhost:5173
2. Enter any research topic in the text area
   - e.g. "Global EV Battery Market 2025 competitive analysis"
3. Click **Launch Research Crew** or press Ctrl+Enter
4. Wait 60–180 seconds for the agent crew to research and write
5. Read, copy, or download your executive report

## 4 — Saved Reports

All generated reports are automatically saved to:
  backend/reports/YYYYMMDD_HHMMSS_topic_slug.md

You can also list and retrieve them via the API:
  GET  http://localhost:8000/api/reports
  GET  http://localhost:8000/api/reports/{filename}

## 5 — Health Check

```powershell
curl http://localhost:8000/api/health
```

Expected response:
```json
{"status": "ok", "timestamp": "...", "groq_key_configured": true}
```

## Project Structure

```
market_intelligence_agent/
├── backend/
│   ├── app/
│   │   ├── main.py              ← FastAPI server
│   │   ├── agents/
│   │   │   └── research_crew.py ← CrewAI orchestration
│   │   └── tools/
│   │       └── search_tools.py  ← DuckDuckGo + BeautifulSoup
│   ├── reports/                 ← Generated reports saved here
│   ├── requirements.txt
│   └── .env                     ← Add your GROQ_API_KEY here
└── frontend/
    ├── src/
    │   ├── App.jsx
    │   └── components/
    │       ├── Dashboard.jsx
    │       ├── LoadingIndicator.jsx
    │       └── ReportDisplay.jsx
    ├── tailwind.config.js
    └── vite.config.js
```
