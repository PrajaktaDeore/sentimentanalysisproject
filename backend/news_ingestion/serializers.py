from rest_framework import serializers


class IngestResultSerializer(serializers.Serializer):
    source_url = serializers.URLField()
    tracked_stocks = serializers.ListField(
        child=serializers.CharField(),
    )
    headline_count = serializers.IntegerField()
    fetched_at = serializers.DateTimeField()


class HeadlineSerializer(serializers.Serializer):
    stock_name = serializers.CharField()
    headline = serializers.CharField()
    headline_length = serializers.IntegerField()
    word_count = serializers.IntegerField()
    sentiment_label = serializers.CharField()
    sentiment_score = serializers.FloatField()
    sentiment_confidence = serializers.FloatField()
    sentiment_model = serializers.CharField()
    source_url = serializers.URLField()
    fetched_at = serializers.DateTimeField()


class EdaMetricSerializer(serializers.Serializer):
    metric_name = serializers.CharField()
    metric_value = serializers.CharField()
    stock_name = serializers.CharField(allow_null=True, required=False)
    fetched_at = serializers.DateTimeField()


class GoldSummarySerializer(serializers.Serializer):
    snapshot_date = serializers.CharField()
    total_headlines = serializers.IntegerField()
    tracked_stocks = serializers.IntegerField()
    average_sentiment_score = serializers.FloatField()
    overall_sentiment = serializers.CharField()
    sentiment_model = serializers.CharField()
    stock_distribution_json = serializers.CharField()
    top_headlines_json = serializers.CharField()
    fetched_at = serializers.DateTimeField()
