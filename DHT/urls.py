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
    ReleveCreateAPIView,
    SimulationTickAPIView,
)
from .views import archivage_view, dashboard_view, favicon_view, login_view, logout_view

urlpatterns = [
    path("favicon.ico", favicon_view, name="favicon"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("", dashboard_view, name="dashboard"),
    path("dashboard/", dashboard_view, name="dashboard-alias"),
    path("archivage/", archivage_view, name="archivage"),
    path("list/", Dlist, name="dht-list"),
    path("post/", Dhtviews.as_view(), name="dht-create"),
    path("api/releves/", ReleveCreateAPIView.as_view(), name="api-releves-create"),
    path("api/auth/login/", LoginAPIView.as_view(), name="api-auth-login"),
    path("api/auth/logout/", LogoutAPIView.as_view(), name="api-auth-logout"),
    path("api/auth/me/", CurrentUserAPIView.as_view(), name="api-auth-me"),
    path("api/dashboard/", DashboardAPIView.as_view(), name="api-dashboard"),
    path("api/simulation/tick/", SimulationTickAPIView.as_view(), name="api-simulation-tick"),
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
