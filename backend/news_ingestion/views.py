from django.http import FileResponse, JsonResponse
from django.views.decorators.http import require_GET, require_http_methods

from .services import (
    fetch_and_store_raw_headlines,
    fetch_analyst_report_rows,
    fetch_company_sentiment_rows,
    fetch_research_report_rows,
    fetch_table_rows,
    process_bronze_to_silver,
    save_markdown_report,
    save_pdf_report,
)


@require_http_methods(["POST", "GET"])
def ingest_headlines_view(request):
    try:
        payload = fetch_and_store_raw_headlines()
        return JsonResponse(
            {
                "status": "success",
                "message": "Moneycontrol headlines fetched and stored as raw Bronze data.",
                "data": payload,
            }
        )
    except Exception as exc:
        return JsonResponse(
            {
                "status": "error",
                "message": str(exc),
            },
            status=500,
        )


@require_http_methods(["POST", "GET"])
def process_headlines_view(request):
    try:
        model_level = request.GET.get("model_level") or request.POST.get("model_level")
        payload = process_bronze_to_silver(model_level=model_level)
        return JsonResponse(
            {
                "status": "success",
                "message": payload["message"],
                "data": payload,
            }
        )
    except Exception as exc:
        return JsonResponse(
            {
                "status": "error",
                "message": str(exc),
            },
            status=500,
        )


@require_GET
def headlines_view(request):
    rows = fetch_table_rows(
        """
        SELECT stock_name, headline, headline_length, word_count,
               sentiment_label, sentiment_score, sentiment_confidence,
               sentiment_model, source_url, fetched_at
        FROM silver_moneycontrol_headlines
        ORDER BY stock_name ASC, id DESC
        """
    )
    return JsonResponse(
        {
            "status": "success",
            "count": len(rows),
            "data": rows,
        }
    )


@require_GET
def summary_view(request):
    summary_rows = fetch_table_rows(
        """
        SELECT snapshot_date, total_headlines, tracked_stocks,
               average_sentiment_score, overall_sentiment, sentiment_model,
               stock_distribution_json, top_headlines_json, fetched_at
        FROM gold_moneycontrol_summary
        ORDER BY id DESC
        LIMIT 1
        """
    )
    eda_rows = fetch_table_rows(
        """
        SELECT metric_name, metric_value, stock_name, fetched_at
        FROM silver_moneycontrol_eda
        ORDER BY id ASC
        """
    )
    return JsonResponse(
        {
            "status": "success",
            "summary": summary_rows[0] if summary_rows else None,
            "eda": eda_rows,
        }
    )


@require_GET
def company_sentiment_view(request):
    rows = fetch_company_sentiment_rows()
    return JsonResponse(
        {
            "status": "success",
            "count": len(rows),
            "data": rows,
        }
    )


@require_GET
def research_report_view(request):
    try:
        stock_name = request.GET.get("stock")
        rows = fetch_research_report_rows(stock_name=stock_name)
        return JsonResponse(
            {
                "status": "success",
                "count": len(rows),
                "data": rows,
            }
        )
    except Exception as exc:
        return JsonResponse(
            {
                "status": "error",
                "message": str(exc),
            },
            status=500,
        )


@require_GET
def analyst_report_view(request):
    try:
        stock_name = request.GET.get("stock")
        rows = fetch_analyst_report_rows(stock_name=stock_name)
        return JsonResponse(
            {
                "status": "success",
                "count": len(rows),
                "data": rows,
            }
        )
    except Exception as exc:
        return JsonResponse(
            {
                "status": "error",
                "message": str(exc),
            },
            status=500,
        )


@require_GET
def export_markdown_view(request):
    try:
        stock_name = request.GET.get("stock")
        if not stock_name:
            raise ValueError("Pass a stock query parameter, for example ?stock=TCS")
        payload = save_markdown_report(stock_name=stock_name)
        return FileResponse(
            open(payload["file_path"], "rb"),
            as_attachment=True,
            filename=payload["file_name"],
            content_type="text/markdown",
        )
    except Exception as exc:
        return JsonResponse(
            {
                "status": "error",
                "message": str(exc),
            },
            status=500,
        )


@require_GET
def export_pdf_view(request):
    try:
        stock_name = request.GET.get("stock")
        if not stock_name:
            raise ValueError("Pass a stock query parameter, for example ?stock=TCS")
        payload = save_pdf_report(stock_name=stock_name)
        return FileResponse(
            open(payload["file_path"], "rb"),
            as_attachment=True,
            filename=payload["file_name"],
            content_type="application/pdf",
        )
    except Exception as exc:
        return JsonResponse(
            {
                "status": "error",
                "message": str(exc),
            },
            status=500,
        )
