from django.db import models


class BronzeStockHeadline(models.Model):
    stock_name = models.CharField(max_length=100)
    headline = models.TextField()
    source_url = models.URLField(max_length=500)
    raw_payload = models.TextField()
    fetched_at = models.DateTimeField()

    class Meta:
        db_table = "bronze_moneycontrol_headlines"
        ordering = ["-fetched_at", "stock_name"]

    def __str__(self) -> str:
        return f"Bronze | {self.stock_name}"


class SilverStockHeadline(models.Model):
    stock_name = models.CharField(max_length=100)
    headline = models.TextField()
    headline_length = models.PositiveIntegerField()
    word_count = models.PositiveIntegerField()
    sentiment_label = models.CharField(max_length=20, default="neutral")
    sentiment_score = models.FloatField(default=0.0)
    sentiment_confidence = models.FloatField(default=0.0)
    sentiment_model = models.CharField(max_length=50, default="finbert")
    source_url = models.URLField(max_length=500)
    fetched_at = models.DateTimeField()

    class Meta:
        db_table = "silver_moneycontrol_headlines"
        ordering = ["-fetched_at", "stock_name"]

    def __str__(self) -> str:
        return f"Silver | {self.stock_name}"


class GoldStockSummary(models.Model):
    snapshot_date = models.DateField()
    total_headlines = models.PositiveIntegerField()
    tracked_stocks = models.PositiveIntegerField()
    average_sentiment_score = models.FloatField(default=0.0)
    overall_sentiment = models.CharField(max_length=20, default="neutral")
    sentiment_model = models.CharField(max_length=50, default="finbert")
    stock_distribution_json = models.TextField()
    top_headlines_json = models.TextField()
    fetched_at = models.DateTimeField()

    class Meta:
        db_table = "gold_moneycontrol_summary"
        ordering = ["-fetched_at"]

    def __str__(self) -> str:
        return f"Gold | {self.snapshot_date}"
