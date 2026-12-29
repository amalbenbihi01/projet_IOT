from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie
def dashboard_view(request):
    """Affiche le tableau de bord web Cold Chain Monitoring."""
    return render(request, "DHT/dashboard.html")
