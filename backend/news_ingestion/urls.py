from django.urls import path

from .views import (
    analyst_report_view,
    company_sentiment_view,
    export_markdown_view,
    export_pdf_view,
    headlines_view,
    ingest_headlines_view,
    process_headlines_view,
    research_report_view,
    summary_view,
)


urlpatterns = [
    path("ingest/", ingest_headlines_view, name="ingest-headlines"),
    path("process/", process_headlines_view, name="process-headlines"),
    path("company-sentiment/", company_sentiment_view, name="company-sentiment"),
    path("research-report/", research_report_view, name="research-report"),
    path("analyst-report/", analyst_report_view, name="analyst-report"),
    path("export/markdown/", export_markdown_view, name="export-markdown"),
    path("export/pdf/", export_pdf_view, name="export-pdf"),
    path("headlines/", headlines_view, name="headlines"),
    path("summary/", summary_view, name="summary"),
]
