# Sentiment Analysis Project

This project is an equity research dashboard that collects stock news headlines, runs sentiment analysis, builds analyst-style reports, and lets you export reports as Markdown or PDF.

It uses:

- `Django` for the backend APIs
- `React + Vite + TypeScript` for the frontend
- `SQLite` for Bronze, Silver, and Gold data storage
- `Moneycontrol` for stock news headlines
- `FinBERT`, general NLP, or LLM-based sentiment scoring

## Project Structure

```text
sentimentanalysisproject/
├─ backend/                  # Django backend
├─ frontend/                 # React Vite frontend
├─ sentiment_warehouse.db    # Main SQLite database
├─ sentiment_results.csv     # Source CSV used in earlier pipeline work
├─ operations.ipynb
└─ README.md
```

## Architecture

The backend follows a Bronze / Silver / Gold pattern:

- `Bronze`: raw stock headline data fetched from Moneycontrol
- `Silver`: processed sentiment-scored headline data
- `Gold`: aggregated company-level sentiment summary and report-ready outputs

High-level workflow:

1. Collect latest headlines for tracked stocks
2. Store raw headlines in Bronze
3. Process and score sentiment into Silver
4. Aggregate company-level signals into Gold
5. Generate research and analyst reports
6. Export reports as Markdown or PDF

## Tracked Stocks

The current frontend/backend flow is built around these 5 stocks:

- `TCS`
- `Infosys`
- `Wipro`
- `HCL Tech`
- `Tech Mahindra`

## Backend Setup

### 1. Open the backend folder

```powershell
cd backend
```

### 2. Create or use the virtual environment

If the virtual environment already exists:

```powershell
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

If you need to create it again:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install backend dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables

Create `backend/.env` from `backend/.env.example`.

Example:

```env
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
GEMINI_API_KEY=
GOOGLE_API_KEY=
GEMINI_SENTIMENT_MODEL=gemini-1.5-flash
OPENAI_API_KEY=
OPENAI_SENTIMENT_MODEL=gpt-4.1-mini
```

Notes:

- `GEMINI_API_KEY` or `GOOGLE_API_KEY` is needed for Gemini-based LLM flows
- `OPENAI_API_KEY` can be used as a fallback LLM provider
- if LLM scoring fails, the backend falls back to `FinBERT`

### 5. Run the backend

```powershell
python manage.py runserver
```

Backend URL:

- `http://127.0.0.1:8000`

## Frontend Setup

### 1. Open the frontend folder

```powershell
cd frontend
```

### 2. Install frontend dependencies

```powershell
npm install
```

### 3. Run the frontend

```powershell
npm run dev
```

Frontend URL:

- `http://localhost:5173`

### 4. Production build

```powershell
npm run build
```

## Backend Dependencies

The backend currently uses:

- `beautifulsoup4`
- `django`
- `djangorestframework`
- `google-generativeai`
- `openai`
- `python-dotenv`
- `requests`
- `reportlab`
- `torch`
- `transformers`
- `yfinance`

## Frontend Dependencies

The frontend currently uses:

- `react`
- `react-dom`
- `react-router-dom`
- `typescript`
- `vite`

## Database

The project uses a single SQLite database:

- [sentiment_warehouse.db](./sentiment_warehouse.db)

It stores the Bronze, Silver, and Gold data used by the backend.

## Main API Endpoints

Base URL:

- `http://127.0.0.1:8000/api/`

Endpoints:

- `GET /api/ingest/`
  - fetches latest Moneycontrol headlines and stores raw data in Bronze
- `GET /api/process/?model_level=finbert`
  - processes Bronze data into Silver and Gold
- `GET /api/headlines/`
  - returns processed headline rows
- `GET /api/summary/`
  - returns Gold summary and Silver EDA
- `GET /api/company-sentiment/`
  - returns company-level final sentiment values
- `GET /api/research-report/?stock=TCS`
  - returns structured research report data
- `GET /api/analyst-report/?stock=TCS`
  - returns LLM-style analyst report output
- `GET /api/export/markdown/?stock=TCS`
  - exports and downloads a Markdown report
- `GET /api/export/pdf/?stock=TCS`
  - exports and downloads a PDF report

## Sentiment Model Levels

You can process headlines using different model levels:

- `general`
  - standard Hugging Face sentiment pipeline
- `finbert`
  - domain-specific financial sentiment model
- `llm`
  - Gemini/OpenAI style scoring with fallback to `FinBERT`

Example:

```powershell
curl "http://127.0.0.1:8000/api/process/?model_level=finbert"
curl "http://127.0.0.1:8000/api/process/?model_level=llm"
```

## Report Export

Generated report files are saved inside:

- `backend/exports/`

Examples:

- `backend/exports/tcs-report.md`
- `backend/exports/tcs-report.pdf`

The frontend `Download PDF` button on the Report page downloads the selected stock report and the backend also saves a copy in `backend/exports`.

## Frontend Pages

The frontend currently includes two main pages:

- `Home`
  - dashboard cards and sentiment charts
- `Report`
  - stock-specific analyst report, news drivers, fundamentals, and PDF download

## Typical Run Flow

Start backend:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
python manage.py runserver
```

Start frontend:

```powershell
cd frontend
npm run dev
```

Then use the app in this order:

1. Run headline ingestion
2. Run sentiment processing
3. Open the frontend Home page
4. Go to the Report page
5. Select a stock
6. Download the PDF report

## Postman

Postman files are available in:

- `backend/postman/`

These can be used to test all backend APIs locally.

## Notes

- The project is configured for local development
- Django is using the development server by default
- `google-generativeai` currently works but shows a deprecation warning; migrating to `google.genai` would be a good future cleanup step
- if a pasted API key has been exposed, rotate it before sharing or deploying the project
