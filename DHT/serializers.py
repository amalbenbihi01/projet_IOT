from django.utils import timezone
from rest_framework import serializers
from .models import Acknowledgment, Comment, Incident, Measurement, Refrigerator


class DHT11serialize(serializers.ModelSerializer):
    """Serializer historique conservé pour GET /list/ et POST /post/."""

    date = serializers.DateTimeField(source="recorded_at", read_only=True)
    device_uid = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=False,
    )

    class Meta:
        model = Measurement
        fields = ["id", "temperature", "humidity", "date", "device_uid"]
        read_only_fields = ["id", "date"]


class RefrigeratorSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Refrigerator
        fields = ["id", "code", "name", "location", "min_temp", "max_temp", "is_active"]


class MeasurementHistorySerializer(serializers.ModelSerializer):
    refrigerator_code = serializers.CharField(source="refrigerator.code", read_only=True)
    sensor_uid = serializers.SerializerMethodField()

    class Meta:
        model = Measurement
        fields = [
            "id",
            "refrigerator_code",
            "sensor_uid",
            "temperature",
            "humidity",
            "recorded_at",
        ]

    def get_sensor_uid(self, obj):
        return obj.sensor.device_uid if obj.sensor else None


class AcknowledgmentSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = Acknowledgment
        fields = ["id", "incident_id", "username", "role_at_ack", "note", "acknowledged_at"]


class CommentCreateSerializer(serializers.Serializer):
    content = serializers.CharField(required=True, allow_blank=False, trim_whitespace=True)


class CommentSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "incident_id", "username", "content", "created_at"]


class OpenIncidentSummarySerializer(serializers.ModelSerializer):
    duration_seconds = serializers.SerializerMethodField()
    acknowledgments = AcknowledgmentSerializer(many=True, read_only=True)
    comments = CommentSerializer(many=True, read_only=True)

    class Meta:
        model = Incident
        fields = [
            "id",
            "status",
            "severity",
            "escalation_level",
            "is_acknowledged",
            "opened_at",
            "duration_seconds",
            "trigger_temp",
            "min_temp_observed",
            "max_temp_observed",
            "out_of_range_count",
            "acknowledgments",
            "comments",
        ]

    def get_duration_seconds(self, obj):
        if obj.status != Incident.Status.OPEN:
            return obj.duration_seconds
        now = timezone.now()
        return max(0, int((now - obj.opened_at).total_seconds()))


class IncidentDetailSerializer(OpenIncidentSummarySerializer):
    refrigerator_code = serializers.CharField(source="refrigerator.code", read_only=True)
    archived_by_username = serializers.CharField(
        source="archived_by.username", read_only=True, default=None
    )

    class Meta(OpenIncidentSummarySerializer.Meta):
        fields = [
            "id",
            "refrigerator_code",
            *OpenIncidentSummarySerializer.Meta.fields,
            "closed_at",
            "archived_at",
            "archived_by_username",
        ]


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True, allow_blank=False)
    password = serializers.CharField(required=True, allow_blank=False, write_only=True)


class AcknowledgmentCreateSerializer(serializers.Serializer):
    note = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
        default="",
    )


class ArchivedIncidentSerializer(serializers.ModelSerializer):
    archived_by_username = serializers.CharField(
        source="archived_by.username", read_only=True
    )

    class Meta:
        model = Incident
        fields = [
            "id",
            "status",
            "opened_at",
            "closed_at",
            "duration_seconds",
            "archived_at",
            "archived_by_username",
        ]
