import json
import os
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from io import BytesIO
from pathlib import Path

import google.generativeai as genai
import requests
import yfinance as yf
from bs4 import BeautifulSoup
from django.utils import timezone
from openai import OpenAI
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from transformers import pipeline

from .models import BronzeStockHeadline, GoldStockSummary, SilverStockHeadline


BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent
DATABASE_PATH = ROOT_DIR / "sentiment_warehouse.db"
EXPORTS_DIR = BASE_DIR / "exports"
MONEYCONTROL_STOCKS_URL = "https://www.moneycontrol.com/news/business/stocks/"
REQUEST_HEADERS = {"User-Agent": "Mozilla/5.0"}
TARGET_STOCKS = [
    "Infosys",
    "TCS",
    "Wipro",
    "HCL Tech",
    "Tech Mahindra",
]
STOCK_TICKER_MAP = {
    "Infosys": "INFY.NS",
    "TCS": "TCS.NS",
    "Wipro": "WIPRO.NS",
    "HCL Tech": "HCLTECH.NS",
    "Tech Mahindra": "TECHM.NS",
}
GENERAL_MODEL_LEVEL = "general"
FINBERT_MODEL_LEVEL = "finbert"
LLM_MODEL_LEVEL = "llm"
SUPPORTED_MODEL_LEVELS = {
    GENERAL_MODEL_LEVEL,
    FINBERT_MODEL_LEVEL,
    LLM_MODEL_LEVEL,
}
GENERAL_PIPELINE_MODEL = "distilbert/distilbert-base-uncased-finetuned-sst-2-english"
FINBERT_PIPELINE_MODEL = "ProsusAI/finbert"
OPENAI_SENTIMENT_MODEL = os.getenv("OPENAI_SENTIMENT_MODEL", "gpt-4.1-mini")
GEMINI_SENTIMENT_MODEL = os.getenv("GEMINI_SENTIMENT_MODEL", "gemini-1.5-flash")
GENERAL_SENTIMENT_PIPELINE = None
FINBERT_SENTIMENT_PIPELINE = None


def ensure_exports_dir() -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)


def ensure_silver_eda_table() -> None:
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS silver_moneycontrol_eda (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                metric_name TEXT NOT NULL,
                metric_value TEXT NOT NULL,
                stock_name TEXT,
                fetched_at TEXT NOT NULL
            )
            """
        )
        connection.commit()


def normalize_model_level(model_level: str | None) -> str:
    normalized = (model_level or FINBERT_MODEL_LEVEL).strip().lower()
    if normalized not in SUPPORTED_MODEL_LEVELS:
        raise ValueError(
            f"Unsupported model level '{model_level}'. Use one of: general, finbert, llm."
        )
    return normalized


def get_general_pipeline():
    global GENERAL_SENTIMENT_PIPELINE
    if GENERAL_SENTIMENT_PIPELINE is None:
        GENERAL_SENTIMENT_PIPELINE = pipeline(
            "sentiment-analysis",
            model=GENERAL_PIPELINE_MODEL,
        )
    return GENERAL_SENTIMENT_PIPELINE


def get_finbert_pipeline():
    global FINBERT_SENTIMENT_PIPELINE
    if FINBERT_SENTIMENT_PIPELINE is None:
        FINBERT_SENTIMENT_PIPELINE = pipeline(
            "sentiment-analysis",
            model=FINBERT_PIPELINE_MODEL,
        )
    return FINBERT_SENTIMENT_PIPELINE


def normalize_sentiment(label: str, confidence: float, model_level: str) -> tuple[str, float]:
    normalized_label = label.strip().lower()

    if normalized_label == "positive":
        return "positive", 1.0
    if normalized_label == "negative":
        return "negative", -1.0
    return "neutral", 0.0


def analyze_with_general_model(text: str) -> dict:
    result = get_general_pipeline()(text)[0]
    sentiment_label, sentiment_score = normalize_sentiment(
        result["label"],
        float(result["score"]),
        GENERAL_MODEL_LEVEL,
    )
    return {
        "sentiment_label": sentiment_label,
        "sentiment_score": sentiment_score,
        "sentiment_confidence": round(float(result["score"]), 6),
        "sentiment_model": GENERAL_MODEL_LEVEL,
    }


def analyze_with_finbert(text: str) -> dict:
    result = get_finbert_pipeline()(text)[0]
    sentiment_label, sentiment_score = normalize_sentiment(
        result["label"],
        float(result["score"]),
        FINBERT_MODEL_LEVEL,
    )
    return {
        "sentiment_label": sentiment_label,
        "sentiment_score": sentiment_score,
        "sentiment_confidence": round(float(result["score"]), 6),
        "sentiment_model": FINBERT_MODEL_LEVEL,
    }


def analyze_with_llm(text: str) -> dict:
    gemini_api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if gemini_api_key:
        try:
            genai.configure(api_key=gemini_api_key)
            model = genai.GenerativeModel(GEMINI_SENTIMENT_MODEL)
            response = model.generate_content(
                (
                    "You are a financial sentiment classifier. "
                    "Return strict JSON only with keys: sentiment_label, sentiment_score, sentiment_confidence. "
                    "sentiment_label must be positive, negative, or neutral. "
                    "sentiment_score must be between -1 and 1. "
                    "sentiment_confidence must be between 0 and 1. "
                    f"Headline: {text}"
                )
            )
            payload_text = response.text.strip()
            if payload_text.startswith("```"):
                payload_text = payload_text.strip("`")
                if payload_text.lower().startswith("json"):
                    payload_text = payload_text[4:].strip()
            payload = json.loads(payload_text)
            return {
                "sentiment_label": payload["sentiment_label"],
                "sentiment_score": round(float(payload["sentiment_score"]), 6),
                "sentiment_confidence": round(float(payload["sentiment_confidence"]), 6),
                "sentiment_model": f"{LLM_MODEL_LEVEL}:gemini",
            }
        except Exception:
            fallback_result = analyze_with_finbert(text)
            fallback_result["sentiment_model"] = "llm-fallback:finbert"
            return fallback_result

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        fallback_result = analyze_with_finbert(text)
        fallback_result["sentiment_model"] = "llm-fallback:finbert"
        return fallback_result

    try:
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model=OPENAI_SENTIMENT_MODEL,
            input=[
                {
                    "role": "system",
                    "content": (
                        "You are a financial sentiment classifier. "
                        "Return strict JSON with keys: sentiment_label, sentiment_score, sentiment_confidence. "
                        "sentiment_label must be positive, negative, or neutral. "
                        "sentiment_score must be between -1 and 1. "
                        "sentiment_confidence must be between 0 and 1."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Headline: {text}",
                },
            ],
        )
        payload = json.loads(response.output_text)
        return {
            "sentiment_label": payload["sentiment_label"],
            "sentiment_score": round(float(payload["sentiment_score"]), 6),
            "sentiment_confidence": round(float(payload["sentiment_confidence"]), 6),
            "sentiment_model": f"{LLM_MODEL_LEVEL}:openai",
        }
    except Exception:
        fallback_result = analyze_with_finbert(text)
        fallback_result["sentiment_model"] = "llm-fallback:finbert"
        return fallback_result


def analyze_sentiment(text: str, model_level: str) -> dict:
    if model_level == GENERAL_MODEL_LEVEL:
        return analyze_with_general_model(text)
    if model_level == FINBERT_MODEL_LEVEL:
        return analyze_with_finbert(text)
    return analyze_with_llm(text)


def fetch_moneycontrol_page() -> tuple[str, list[str]]:
    response = requests.get(
        MONEYCONTROL_STOCKS_URL,
        headers=REQUEST_HEADERS,
        timeout=20,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    headlines: list[str] = []

    for title_tag in soup.find_all(["h2", "h3"]):
        headline = title_tag.get_text(" ", strip=True)
        if headline and headline not in headlines:
            headlines.append(headline)

    if not headlines:
        for item in soup.find_all("li", class_="clearfix"):
            title = item.find(["h2", "h3"])
            if title:
                headline = title.get_text(" ", strip=True)
                if headline and headline not in headlines:
                    headlines.append(headline)

    return response.url, headlines


def stock_variants(stock_name: str) -> set[str]:
    variants = {stock_name.lower()}
    if stock_name == "TCS":
        variants.add("tata consultancy services")
    if stock_name == "HCL Tech":
        variants.add("hcl technologies")
    return variants


def filter_stock_headlines(headlines: list[str]) -> list[dict]:
    filtered_rows: list[dict] = []

    for headline in headlines:
        headline_lower = headline.lower()
        for stock_name in TARGET_STOCKS:
            if any(variant in headline_lower for variant in stock_variants(stock_name)):
                filtered_rows.append(
                    {
                        "stock_name": stock_name,
                        "headline": headline.strip(),
                    }
                )
                break

    return filtered_rows


def fetch_and_store_raw_headlines() -> dict:
    source_url, scraped_headlines = fetch_moneycontrol_page()
    bronze_rows = filter_stock_headlines(scraped_headlines)
    fetched_at = timezone.now()

    BronzeStockHeadline.objects.bulk_create(
        [
            BronzeStockHeadline(
                stock_name=row["stock_name"],
                headline=row["headline"],
                source_url=source_url,
                raw_payload=json.dumps(
                    {
                        "stock_name": row["stock_name"],
                        "headline": row["headline"],
                        "source_url": source_url,
                    },
                    ensure_ascii=True,
                ),
                fetched_at=fetched_at,
            )
            for row in bronze_rows
        ]
    )

    return {
        "source_url": source_url,
        "tracked_stocks": TARGET_STOCKS,
        "bronze_records_created": len(bronze_rows),
        "fetched_at": fetched_at.isoformat(),
    }


def latest_bronze_batch() -> tuple[datetime | None, list[BronzeStockHeadline]]:
    latest_row = BronzeStockHeadline.objects.order_by("-fetched_at").first()
    if latest_row is None:
        return None, []

    batch_rows = list(BronzeStockHeadline.objects.order_by("id"))
    return latest_row.fetched_at, batch_rows


def build_silver_rows(
    bronze_rows: list[BronzeStockHeadline],
    model_level: str,
) -> list[SilverStockHeadline]:
    silver_rows: list[SilverStockHeadline] = []

    for row in bronze_rows:
        headline = row.headline.strip()
        sentiment = analyze_sentiment(headline, model_level)
        silver_rows.append(
            SilverStockHeadline(
                stock_name=row.stock_name,
                headline=headline,
                headline_length=len(headline),
                word_count=len(headline.split()),
                sentiment_label=sentiment["sentiment_label"],
                sentiment_score=sentiment["sentiment_score"],
                sentiment_confidence=sentiment["sentiment_confidence"],
                sentiment_model=sentiment["sentiment_model"],
                source_url=row.source_url,
                fetched_at=row.fetched_at,
            )
        )

    return silver_rows


def build_eda_rows(silver_rows: list[SilverStockHeadline], fetched_at: datetime) -> list[dict]:
    counts_by_stock = Counter(row.stock_name for row in silver_rows)
    counts_by_sentiment = Counter(row.sentiment_label for row in silver_rows)
    metrics = [
        {
            "metric_name": "total_headlines",
            "metric_value": str(len(silver_rows)),
            "stock_name": None,
            "fetched_at": fetched_at.isoformat(),
        },
    ]

    if silver_rows:
        average_length = sum(row.headline_length for row in silver_rows) / len(silver_rows)
        average_word_count = sum(row.word_count for row in silver_rows) / len(silver_rows)
        average_sentiment_score = sum(row.sentiment_score for row in silver_rows) / len(silver_rows)
        metrics.extend(
            [
                {
                    "metric_name": "average_headline_length",
                    "metric_value": f"{average_length:.2f}",
                    "stock_name": None,
                    "fetched_at": fetched_at.isoformat(),
                },
                {
                    "metric_name": "average_word_count",
                    "metric_value": f"{average_word_count:.2f}",
                    "stock_name": None,
                    "fetched_at": fetched_at.isoformat(),
                },
                {
                    "metric_name": "average_sentiment_score",
                    "metric_value": f"{average_sentiment_score:.6f}",
                    "stock_name": None,
                    "fetched_at": fetched_at.isoformat(),
                },
            ]
        )

    for sentiment_label in ["positive", "neutral", "negative"]:
        metrics.append(
            {
                "metric_name": f"{sentiment_label}_headline_count",
                "metric_value": str(counts_by_sentiment.get(sentiment_label, 0)),
                "stock_name": None,
                "fetched_at": fetched_at.isoformat(),
            }
        )

    for stock_name in TARGET_STOCKS:
        stock_rows = [row for row in silver_rows if row.stock_name == stock_name]
        final_sentiment = 0.0
        if stock_rows:
            final_sentiment = sum(row.sentiment_score for row in stock_rows) / len(stock_rows)
        metrics.append(
            {
                "metric_name": "headline_count",
                "metric_value": str(counts_by_stock.get(stock_name, 0)),
                "stock_name": stock_name,
                "fetched_at": fetched_at.isoformat(),
            }
        )
        metrics.append(
            {
                "metric_name": "final_sentiment",
                "metric_value": f"{final_sentiment:.6f}",
                "stock_name": stock_name,
                "fetched_at": fetched_at.isoformat(),
            }
        )

    return metrics


def build_gold_summary(silver_rows: list[SilverStockHeadline], fetched_at: datetime) -> GoldStockSummary:
    grouped: dict[str, list[SilverStockHeadline]] = defaultdict(list)
    for row in silver_rows:
        grouped[row.stock_name].append(row)

    average_sentiment_score = 0.0
    overall_sentiment = "neutral"
    sentiment_model = FINBERT_MODEL_LEVEL
    if silver_rows:
        average_sentiment_score = sum(row.sentiment_score for row in silver_rows) / len(silver_rows)
        sentiment_model = silver_rows[0].sentiment_model
        if average_sentiment_score > 0.20:
            overall_sentiment = "positive"
        elif average_sentiment_score < -0.20:
            overall_sentiment = "negative"

    top_headlines = []
    company_sentiment = []
    for stock_name in TARGET_STOCKS:
        stock_rows = sorted(
            grouped.get(stock_name, []),
            key=lambda item: (abs(item.sentiment_score), item.sentiment_confidence),
            reverse=True,
        )
        stock_group = grouped.get(stock_name, [])
        if stock_group:
            final_sentiment = sum(item.sentiment_score for item in stock_group) / len(stock_group)
            company_sentiment.append(
                {
                    "stock_name": stock_name,
                    "headline_count": len(stock_group),
                    "final_sentiment": round(final_sentiment, 6),
                }
            )
        if stock_rows:
            top_headlines.append(
                {
                    "stock_name": stock_name,
                    "headline": stock_rows[0].headline,
                    "sentiment_label": stock_rows[0].sentiment_label,
                    "sentiment_score": stock_rows[0].sentiment_score,
                }
            )

    return GoldStockSummary(
        snapshot_date=fetched_at.date(),
        total_headlines=len(silver_rows),
        tracked_stocks=len(TARGET_STOCKS),
        average_sentiment_score=round(average_sentiment_score, 6),
        overall_sentiment=overall_sentiment,
        sentiment_model=sentiment_model,
        stock_distribution_json=json.dumps(
            {
                "headline_distribution": {stock: len(grouped.get(stock, [])) for stock in TARGET_STOCKS},
                "company_sentiment": company_sentiment,
            },
            ensure_ascii=True,
        ),
        top_headlines_json=json.dumps(top_headlines, ensure_ascii=True),
        fetched_at=fetched_at,
    )


def replace_silver_eda_rows(eda_rows: list[dict]) -> None:
    ensure_silver_eda_table()
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute("DELETE FROM silver_moneycontrol_eda")
        connection.executemany(
            """
            INSERT INTO silver_moneycontrol_eda (
                metric_name, metric_value, stock_name, fetched_at
            ) VALUES (?, ?, ?, ?)
            """,
            [
                (
                    row["metric_name"],
                    row["metric_value"],
                    row["stock_name"],
                    row["fetched_at"],
                )
                for row in eda_rows
            ],
        )
        connection.commit()


def process_bronze_to_silver(model_level: str | None = None) -> dict:
    normalized_model_level = normalize_model_level(model_level)
    fetched_at, bronze_rows = latest_bronze_batch()
    if fetched_at is None:
        return {
            "message": "No Bronze data available to process.",
            "bronze_records_found": 0,
            "silver_records_created": 0,
        }

    silver_rows = build_silver_rows(bronze_rows, normalized_model_level)
    eda_rows = build_eda_rows(silver_rows, fetched_at)
    gold_summary = build_gold_summary(silver_rows, fetched_at)

    SilverStockHeadline.objects.all().delete()
    GoldStockSummary.objects.all().delete()
    SilverStockHeadline.objects.bulk_create(silver_rows)
    gold_summary.save()
    replace_silver_eda_rows(eda_rows)

    return {
        "message": "Bronze data processed into Silver and Gold tables.",
        "bronze_records_found": len(bronze_rows),
        "silver_records_created": len(silver_rows),
        "processed_batch_timestamp": fetched_at.isoformat(),
        "sentiment_model_level": normalized_model_level,
    }


def fetch_table_rows(query: str, params: tuple = ()) -> list[dict]:
    ensure_silver_eda_table()
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def fetch_company_sentiment_rows() -> list[dict]:
    silver_rows = list(
        SilverStockHeadline.objects.all().order_by("stock_name", "id")
    )
    grouped: dict[str, list[SilverStockHeadline]] = defaultdict(list)
    for row in silver_rows:
        grouped[row.stock_name].append(row)

    company_rows = []
    for stock_name in TARGET_STOCKS:
        stock_group = grouped.get(stock_name, [])
        final_sentiment = 0.0
        sentiment_label = "neutral"
        sentiment_model = None

        if stock_group:
            final_sentiment = sum(item.sentiment_score for item in stock_group) / len(stock_group)
            sentiment_model = stock_group[0].sentiment_model
            if final_sentiment > 0:
                sentiment_label = "positive"
            elif final_sentiment < 0:
                sentiment_label = "negative"

        company_rows.append(
            {
                "stock_name": stock_name,
                "headline_count": len(stock_group),
                "final_sentiment": round(final_sentiment, 6),
                "sentiment_label": sentiment_label,
                "sentiment_model": sentiment_model,
            }
        )

    return company_rows


def format_earnings_performance(info: dict) -> str:
    quarterly_growth = info.get("earningsQuarterlyGrowth")
    revenue_growth = info.get("revenueGrowth")

    if quarterly_growth is not None:
        return f"Quarterly earnings growth: {round(float(quarterly_growth) * 100, 2)}%"
    if revenue_growth is not None:
        return f"Revenue growth: {round(float(revenue_growth) * 100, 2)}%"
    return "Recent earnings performance not available"


def fetch_fundamental_context(stock_name: str) -> dict:
    ticker_symbol = STOCK_TICKER_MAP[stock_name]
    ticker = yf.Ticker(ticker_symbol)
    info = ticker.info
    current_price = info.get("currentPrice") or info.get("regularMarketPrice")
    pe_ratio = info.get("trailingPE")

    return {
        "ticker": ticker_symbol,
        "current_price": current_price,
        "pe_ratio": pe_ratio,
        "earnings_performance": format_earnings_performance(info),
    }


def build_top_news_drivers(stock_name: str) -> list[dict]:
    stock_rows = list(
        SilverStockHeadline.objects.filter(stock_name=stock_name).order_by("-sentiment_confidence", "-id")[:3]
    )
    return [
        {
            "headline": row.headline,
            "sentiment_label": row.sentiment_label,
            "sentiment_score": row.sentiment_score,
            "sentiment_confidence": row.sentiment_confidence,
        }
        for row in stock_rows
    ]


def fetch_research_report_rows(stock_name: str | None = None) -> list[dict]:
    company_sentiment_rows = fetch_company_sentiment_rows()
    report_rows = []

    for company_row in company_sentiment_rows:
        current_stock_name = company_row["stock_name"]
        if stock_name and current_stock_name.lower() != stock_name.lower():
            continue
        report_rows.append(
            {
                "stock_name": current_stock_name,
                "sentiment_trend": {
                    "final_sentiment": company_row["final_sentiment"],
                    "sentiment_label": company_row["sentiment_label"],
                    "headline_count": company_row["headline_count"],
                    "sentiment_model": company_row["sentiment_model"],
                },
                "key_news_drivers": build_top_news_drivers(current_stock_name),
                "fundamental_context": fetch_fundamental_context(current_stock_name),
            }
        )

    return report_rows


def build_equity_research_prompt(stock_report: dict) -> str:
    return (
        "Act as a Senior Equity Researcher focused on short-term market outlook.\n"
        "Use the provided sentiment trend, key news drivers, and fundamental context.\n"
        "Explain why sentiment is shifting and what it means for the stock's short-term outlook.\n"
        "Return strict JSON with keys: executive_summary, sentiment_analysis, risk_assessment, investment_verdict.\n"
        "investment_verdict must be Bullish, Neutral, or Bearish.\n\n"
        f"Stock: {stock_report['stock_name']}\n"
        f"Sentiment Trend: {json.dumps(stock_report['sentiment_trend'], ensure_ascii=True)}\n"
        f"Key News Drivers: {json.dumps(stock_report['key_news_drivers'], ensure_ascii=True)}\n"
        f"Fundamental Context: {json.dumps(stock_report['fundamental_context'], ensure_ascii=True)}\n"
    )


def verdict_from_sentiment(final_sentiment: float) -> str:
    if final_sentiment > 0.2:
        return "Bullish"
    if final_sentiment < -0.2:
        return "Bearish"
    return "Neutral"


def fallback_analyst_reasoning(stock_report: dict) -> dict:
    stock_name = stock_report["stock_name"]
    sentiment_trend = stock_report["sentiment_trend"]
    fundamentals = stock_report["fundamental_context"]
    key_news = stock_report["key_news_drivers"]
    final_sentiment = float(sentiment_trend["final_sentiment"])
    verdict = verdict_from_sentiment(final_sentiment)

    if key_news:
        sentiment_analysis = (
            f"{stock_name} has {len(key_news)} recent tracked headline(s). "
            f"The most influential update is '{key_news[0]['headline']}', and the normalized signal is "
            f"{final_sentiment:.2f}, indicating a {sentiment_trend['sentiment_label']} short-term tone."
        )
    else:
        sentiment_analysis = (
            f"No recent tracked headlines were processed for {stock_name}, so the sentiment signal is currently neutral."
        )

    risk_points = []
    earnings_text = fundamentals.get("earnings_performance") or ""
    pe_ratio = fundamentals.get("pe_ratio")
    if "-" in earnings_text:
        risk_points.append("recent earnings momentum appears soft")
    if isinstance(pe_ratio, (int, float)) and pe_ratio > 25:
        risk_points.append("valuation is relatively elevated")
    if not key_news:
        risk_points.append("headline coverage is limited, reducing confidence in the near-term signal")

    risk_assessment = (
        "; ".join(risk_points).capitalize() + "."
        if risk_points
        else "No major near-term headwind stands out from the processed headlines and current fundamental snapshot."
    )

    if verdict == "Bullish":
        executive_summary = (
            f"{stock_name} shows a constructive short-term setup, supported by positive news flow and a favorable sentiment signal."
        )
    elif verdict == "Bearish":
        executive_summary = (
            f"{stock_name} faces a cautious short-term setup as recent signals skew negative."
        )
    else:
        executive_summary = (
            f"{stock_name} currently carries a balanced short-term view with no decisive directional edge from recent signals."
        )

    return {
        "executive_summary": executive_summary,
        "sentiment_analysis": sentiment_analysis,
        "risk_assessment": risk_assessment,
        "investment_verdict": verdict,
    }


def generate_analyst_reasoning(stock_report: dict) -> dict:
    prompt = build_equity_research_prompt(stock_report)
    gemini_api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

    if gemini_api_key:
        try:
            genai.configure(api_key=gemini_api_key)
            model = genai.GenerativeModel(GEMINI_SENTIMENT_MODEL)
            response = model.generate_content(prompt)
            payload_text = response.text.strip()
            if payload_text.startswith("```"):
                payload_text = payload_text.strip("`")
                if payload_text.lower().startswith("json"):
                    payload_text = payload_text[4:].strip()
            return json.loads(payload_text)
        except Exception:
            return fallback_analyst_reasoning(stock_report)

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return fallback_analyst_reasoning(stock_report)

    try:
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model=OPENAI_SENTIMENT_MODEL,
            input=[
                {
                    "role": "system",
                    "content": (
                        "You are a Senior Equity Researcher. "
                        "Return strict JSON with keys: executive_summary, sentiment_analysis, risk_assessment, investment_verdict."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
        )
        return json.loads(response.output_text)
    except Exception:
        return fallback_analyst_reasoning(stock_report)


def fetch_analyst_report_rows(stock_name: str | None = None) -> list[dict]:
    report_rows = fetch_research_report_rows(stock_name=stock_name)
    analyst_rows = []

    for row in report_rows:
        reasoning = generate_analyst_reasoning(row)
        analyst_rows.append(
            {
                "stock_name": row["stock_name"],
                "sentiment_trend": row["sentiment_trend"],
                "key_news_drivers": row["key_news_drivers"],
                "fundamental_context": row["fundamental_context"],
                "analyst_view": {
                    "executive_summary": reasoning["executive_summary"],
                    "sentiment_analysis": reasoning["sentiment_analysis"],
                    "risk_assessment": reasoning["risk_assessment"],
                    "investment_verdict": reasoning["investment_verdict"],
                },
            }
        )

    return analyst_rows


def sanitize_filename(value: str) -> str:
    return "".join(char.lower() if char.isalnum() else "-" for char in value).strip("-")


def markdown_for_report(report: dict) -> str:
    news_lines = [
        f"- {item['headline']} ({item['sentiment_label']}, score={item['sentiment_score']:.2f}, confidence={item['sentiment_confidence']:.2f})"
        for item in report["key_news_drivers"]
    ]
    if not news_lines:
        news_lines = ["- No processed headlines available."]

    fundamentals = report["fundamental_context"]
    analyst = report["analyst_view"]
    sentiment_trend = report["sentiment_trend"]

    return "\n".join(
        [
            f"# {report['stock_name']} Research Report",
            "",
            "## Executive Summary",
            analyst["executive_summary"],
            "",
            "## Sentiment Analysis",
            analyst["sentiment_analysis"],
            "",
            "### Sentiment Trend",
            f"- Final Sentiment: {sentiment_trend['final_sentiment']:.2f}",
            f"- Sentiment Label: {sentiment_trend['sentiment_label']}",
            f"- Headline Count: {sentiment_trend['headline_count']}",
            f"- Sentiment Model: {sentiment_trend['sentiment_model'] or 'N/A'}",
            "",
            "### Key News Drivers",
            *news_lines,
            "",
            "## Risk Assessment",
            analyst["risk_assessment"],
            "",
            "## Fundamental Context",
            f"- Ticker: {fundamentals['ticker']}",
            f"- Current Price: {fundamentals['current_price']}",
            f"- P/E Ratio: {fundamentals['pe_ratio']}",
            f"- Earnings Performance: {fundamentals['earnings_performance']}",
            "",
            "## Investment Verdict",
            analyst["investment_verdict"],
            "",
        ]
    )


def save_markdown_report(stock_name: str) -> dict:
    ensure_exports_dir()
    rows = fetch_analyst_report_rows(stock_name=stock_name)
    if not rows:
        raise ValueError(f"No analyst report data available for stock '{stock_name}'.")

    report = rows[0]
    filename = f"{sanitize_filename(report['stock_name'])}-report.md"
    filepath = EXPORTS_DIR / filename
    filepath.write_text(markdown_for_report(report), encoding="utf-8")

    return {
        "stock_name": report["stock_name"],
        "file_type": "markdown",
        "file_name": filename,
        "file_path": str(filepath),
    }


def wrap_text_lines(text: str, max_width: float, font_name: str = "Helvetica", font_size: int = 11) -> list[str]:
    words = text.split()
    if not words:
        return [""]

    lines: list[str] = []
    current_line = words[0]
    for word in words[1:]:
        candidate = f"{current_line} {word}"
        if stringWidth(candidate, font_name, font_size) <= max_width:
            current_line = candidate
        else:
            lines.append(current_line)
            current_line = word
    lines.append(current_line)
    return lines


def draw_wrapped_text(pdf: canvas.Canvas, text: str, x: float, y: float, max_width: float, font_name: str = "Helvetica", font_size: int = 11, leading: int = 16) -> float:
    pdf.setFont(font_name, font_size)
    for line in wrap_text_lines(text, max_width, font_name, font_size):
        pdf.drawString(x, y, line)
        y -= leading
    return y


def save_pdf_report(stock_name: str) -> dict:
    ensure_exports_dir()
    rows = fetch_analyst_report_rows(stock_name=stock_name)
    if not rows:
        raise ValueError(f"No analyst report data available for stock '{stock_name}'.")

    report = rows[0]
    filename = f"{sanitize_filename(report['stock_name'])}-report.pdf"
    filepath = EXPORTS_DIR / filename
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    margin = 50
    y = height - margin
    content_width = width - (margin * 2)

    pdf.setTitle(f"{report['stock_name']} Research Report")
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(margin, y, f"{report['stock_name']} Research Report")
    y -= 28

    sections = [
        ("Executive Summary", report["analyst_view"]["executive_summary"]),
        ("Sentiment Analysis", report["analyst_view"]["sentiment_analysis"]),
        ("Risk Assessment", report["analyst_view"]["risk_assessment"]),
        ("Investment Verdict", report["analyst_view"]["investment_verdict"]),
        (
            "Fundamental Context",
            (
                f"Ticker: {report['fundamental_context']['ticker']}; "
                f"Current Price: {report['fundamental_context']['current_price']}; "
                f"P/E Ratio: {report['fundamental_context']['pe_ratio']}; "
                f"Earnings Performance: {report['fundamental_context']['earnings_performance']}"
            ),
        ),
        (
            "Key News Drivers",
            " | ".join(item["headline"] for item in report["key_news_drivers"]) or "No processed headlines available.",
        ),
    ]

    for title, body in sections:
        if y < 120:
            pdf.showPage()
            y = height - margin
        pdf.setFont("Helvetica-Bold", 13)
        pdf.drawString(margin, y, title)
        y -= 18
        y = draw_wrapped_text(pdf, body, margin, y, content_width)
        y -= 14

    pdf.save()
    filepath.write_bytes(buffer.getvalue())

    return {
        "stock_name": report["stock_name"],
        "file_type": "pdf",
        "file_name": filename,
        "file_path": str(filepath),
    }
