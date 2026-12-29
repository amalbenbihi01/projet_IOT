from django.urls import path
from .api import (
    CurrentUserAPIView,
    DashboardAPIView,
    Dhtviews,
    Dlist,
    IncidentAckAPIView,
    IncidentArchiveAPIView,
    IncidentCommentAPIView,
    IncidentListAPIView,
    LoginAPIView,
    LogoutAPIView,
    MeasurementExportCSVView,
    MeasurementListAPIView,
)
from .views import dashboard_view

urlpatterns = [
    path("", dashboard_view, name="dashboard"),
    path("dashboard/", dashboard_view, name="dashboard-alias"),
    path("list/", Dlist, name="dht-list"),
    path("post/", Dhtviews.as_view(), name="dht-create"),
    path("api/auth/login/", LoginAPIView.as_view(), name="api-auth-login"),
    path("api/auth/logout/", LogoutAPIView.as_view(), name="api-auth-logout"),
    path("api/auth/me/", CurrentUserAPIView.as_view(), name="api-auth-me"),
    path("api/dashboard/", DashboardAPIView.as_view(), name="api-dashboard"),
    path("api/measurements/", MeasurementListAPIView.as_view(), name="api-measurements"),
    path(
        "api/measurements/export/csv/",
        MeasurementExportCSVView.as_view(),
        name="api-measurements-csv",
    ),
    path("api/incidents/", IncidentListAPIView.as_view(), name="api-incidents"),
    path(
        "api/incidents/<int:pk>/ack/",
        IncidentAckAPIView.as_view(),
        name="api-incident-ack",
    ),
    path(
        "api/incidents/<int:pk>/comment/",
        IncidentCommentAPIView.as_view(),
        name="api-incident-comment",
    ),
    path(
        "api/incidents/<int:pk>/archive/",
        IncidentArchiveAPIView.as_view(),
        name="api-incident-archive",
    ),
]
