import csv
import json
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean


PROJECT_DIR = Path(__file__).resolve().parent
ROOT_DIR = PROJECT_DIR.parent
RAW_CSV_PATH = ROOT_DIR / "sentiment_results.csv"
DATABASE_PATH = ROOT_DIR / "sentiment_warehouse.db"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_raw_rows(csv_path: Path) -> list[dict]:
    if not csv_path.exists():
        raise FileNotFoundError(f"Raw data file not found: {csv_path}")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [dict(row) for row in reader]

    if not rows:
        raise ValueError(f"No rows found in raw data file: {csv_path}")

    return rows


def clean_text(value: str | None) -> str:
    return (value or "").strip()


def parse_float(value: str | None, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def build_silver_rows(raw_rows: list[dict], load_timestamp: str) -> list[dict]:
    silver_rows = []

    for row in raw_rows:
        headline = clean_text(row.get("headline"))
        sentiment = clean_text(row.get("sentiment")).lower() or "unknown"
        confidence = parse_float(row.get("confidence"))
        score = parse_float(row.get("score"))

        silver_rows.append(
            {
                "headline": headline,
                "headline_length": len(headline),
                "word_count": len(headline.split()),
                "sentiment": sentiment,
                "confidence": round(confidence, 6),
                "score": score,
                "is_confident_prediction": int(confidence >= 0.80),
                "load_timestamp": load_timestamp,
            }
        )

    return silver_rows


def build_eda_summary(silver_rows: list[dict], load_timestamp: str) -> list[dict]:
    sentiment_counts = Counter(row["sentiment"] for row in silver_rows)
    confidences = [row["confidence"] for row in silver_rows]
    scores = [row["score"] for row in silver_rows]
    headline_lengths = [row["headline_length"] for row in silver_rows]
    word_counts = [row["word_count"] for row in silver_rows]
    confident_predictions = sum(row["is_confident_prediction"] for row in silver_rows)
    total_rows = len(silver_rows)

    metrics = {
        "row_count": total_rows,
        "average_confidence": round(mean(confidences), 6),
        "average_score": round(mean(scores), 6),
        "min_score": min(scores),
        "max_score": max(scores),
        "positive_count": sentiment_counts.get("positive", 0),
        "negative_count": sentiment_counts.get("negative", 0),
        "neutral_count": sentiment_counts.get("neutral", 0),
        "confident_prediction_count": confident_predictions,
        "confident_prediction_ratio": round(confident_predictions / total_rows, 6),
        "average_headline_length": round(mean(headline_lengths), 2),
        "average_word_count": round(mean(word_counts), 2),
    }

    return [
        {
            "metric_name": metric_name,
            "metric_value": str(metric_value),
            "load_timestamp": load_timestamp,
        }
        for metric_name, metric_value in metrics.items()
    ]


def build_gold_summary(silver_rows: list[dict], load_timestamp: str) -> list[dict]:
    sentiment_counts = Counter(row["sentiment"] for row in silver_rows)
    average_score = mean(row["score"] for row in silver_rows)
    total_rows = len(silver_rows)

    if average_score > 0.20:
        overall_outlook = "positive"
    elif average_score < -0.20:
        overall_outlook = "negative"
    else:
        overall_outlook = "neutral"

    top_confident_rows = sorted(
        silver_rows,
        key=lambda row: (row["confidence"], abs(row["score"])),
        reverse=True,
    )[:3]

    return [
        {
            "snapshot_date": load_timestamp[:10],
            "total_headlines": total_rows,
            "overall_outlook": overall_outlook,
            "average_score": round(average_score, 6),
            "positive_ratio": round(sentiment_counts.get("positive", 0) / total_rows, 6),
            "negative_ratio": round(sentiment_counts.get("negative", 0) / total_rows, 6),
            "neutral_ratio": round(sentiment_counts.get("neutral", 0) / total_rows, 6),
            "top_headlines_json": json.dumps(
                [
                    {
                        "headline": row["headline"],
                        "sentiment": row["sentiment"],
                        "confidence": row["confidence"],
                    }
                    for row in top_confident_rows
                ],
                ensure_ascii=True,
            ),
            "load_timestamp": load_timestamp,
        }
    ]


def create_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS bronze_sentiment_raw (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            headline TEXT NOT NULL,
            sentiment TEXT,
            confidence REAL,
            score REAL,
            raw_payload TEXT NOT NULL,
            source_file TEXT NOT NULL,
            load_timestamp TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS silver_sentiment_cleaned (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            headline TEXT NOT NULL,
            headline_length INTEGER NOT NULL,
            word_count INTEGER NOT NULL,
            sentiment TEXT NOT NULL,
            confidence REAL NOT NULL,
            score REAL NOT NULL,
            is_confident_prediction INTEGER NOT NULL,
            load_timestamp TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS silver_sentiment_eda (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            metric_name TEXT NOT NULL,
            metric_value TEXT NOT NULL,
            load_timestamp TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS gold_sentiment_summary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_date TEXT NOT NULL,
            total_headlines INTEGER NOT NULL,
            overall_outlook TEXT NOT NULL,
            average_score REAL NOT NULL,
            positive_ratio REAL NOT NULL,
            negative_ratio REAL NOT NULL,
            neutral_ratio REAL NOT NULL,
            top_headlines_json TEXT NOT NULL,
            load_timestamp TEXT NOT NULL
        );
        """
    )


def replace_table_data(connection: sqlite3.Connection, raw_rows: list[dict], silver_rows: list[dict], eda_rows: list[dict], gold_rows: list[dict], source_file: str, load_timestamp: str) -> None:
    connection.execute("DELETE FROM bronze_sentiment_raw")
    connection.execute("DELETE FROM silver_sentiment_cleaned")
    connection.execute("DELETE FROM silver_sentiment_eda")
    connection.execute("DELETE FROM gold_sentiment_summary")

    connection.executemany(
        """
        INSERT INTO bronze_sentiment_raw (
            headline, sentiment, confidence, score, raw_payload, source_file, load_timestamp
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                clean_text(row.get("headline")),
                clean_text(row.get("sentiment")),
                parse_float(row.get("confidence")),
                parse_float(row.get("score")),
                json.dumps(row, ensure_ascii=True),
                source_file,
                load_timestamp,
            )
            for row in raw_rows
        ],
    )

    connection.executemany(
        """
        INSERT INTO silver_sentiment_cleaned (
            headline, headline_length, word_count, sentiment, confidence, score,
            is_confident_prediction, load_timestamp
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                row["headline"],
                row["headline_length"],
                row["word_count"],
                row["sentiment"],
                row["confidence"],
                row["score"],
                row["is_confident_prediction"],
                row["load_timestamp"],
            )
            for row in silver_rows
        ],
    )

    connection.executemany(
        """
        INSERT INTO silver_sentiment_eda (metric_name, metric_value, load_timestamp)
        VALUES (?, ?, ?)
        """,
        [
            (row["metric_name"], row["metric_value"], row["load_timestamp"])
            for row in eda_rows
        ],
    )

    connection.executemany(
        """
        INSERT INTO gold_sentiment_summary (
            snapshot_date, total_headlines, overall_outlook, average_score,
            positive_ratio, negative_ratio, neutral_ratio, top_headlines_json, load_timestamp
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                row["snapshot_date"],
                row["total_headlines"],
                row["overall_outlook"],
                row["average_score"],
                row["positive_ratio"],
                row["negative_ratio"],
                row["neutral_ratio"],
                row["top_headlines_json"],
                row["load_timestamp"],
            )
            for row in gold_rows
        ],
    )

    connection.commit()


def run_pipeline() -> None:
    raw_rows = load_raw_rows(RAW_CSV_PATH)
    load_timestamp = utc_now_iso()
    silver_rows = build_silver_rows(raw_rows, load_timestamp)
    eda_rows = build_eda_summary(silver_rows, load_timestamp)
    gold_rows = build_gold_summary(silver_rows, load_timestamp)

    with sqlite3.connect(DATABASE_PATH) as connection:
        create_schema(connection)
        replace_table_data(
            connection=connection,
            raw_rows=raw_rows,
            silver_rows=silver_rows,
            eda_rows=eda_rows,
            gold_rows=gold_rows,
            source_file=RAW_CSV_PATH.name,
            load_timestamp=load_timestamp,
        )

    print(f"Created warehouse database: {DATABASE_PATH}")
    print("Bronze table: bronze_sentiment_raw")
    print("Silver tables: silver_sentiment_cleaned, silver_sentiment_eda")
    print("Gold table: gold_sentiment_summary")


if __name__ == "__main__":
    run_pipeline()
