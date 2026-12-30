from functools import lru_cache
from pathlib import Path
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseNotFound
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie
from .models import RoleChoices


@lru_cache(maxsize=1)
def _load_favicon_bytes():
    ico_path = Path(__file__).resolve().parent / "static" / "DHT" / "img" / "favicon.ico"
    if ico_path.is_file():
        return ico_path.read_bytes()
    return None


def favicon_view(request):
    """Sert localement l'icône /favicon.ico sans requête 404 ni dépendance externe."""
    content = _load_favicon_bytes()
    if content is None:
        return HttpResponseNotFound()
    response = HttpResponse(content, content_type="image/x-icon")
    response["Cache-Control"] = "public, max-age=86400"
    return response


def _resolve_role_label(user):
    if not user or not user.is_authenticated:
        return ""
    group_names = set(user.groups.values_list("name", flat=True))
    for role in (RoleChoices.CEO, RoleChoices.MANAGER, RoleChoices.TECHNICIAN):
        if role in group_names:
            return role
    return RoleChoices.TECHNICIAN


def _resolve_user_initial(user):
    if not user or not user.is_authenticated:
        return "?"
    source = (user.first_name or user.username or "?").strip()
    return source[0].upper() if source else "?"


def _render_workspace(request, active_page):
    return render(
        request,
        "DHT/dashboard.html",
        {
            "active_page": active_page,
            "user_initial": _resolve_user_initial(request.user),
            "user_role": _resolve_role_label(request.user),
        },
    )


@ensure_csrf_cookie
def login_view(request):
    """Page de connexion obligatoire pour accéder aux écrans privés."""
    next_url = (request.POST.get("next") or request.GET.get("next") or "").strip()
    if next_url and not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        next_url = "/"

    if request.user.is_authenticated:
        return redirect(next_url or "/")

    error_message = ""
    entered_username = ""

    if request.method == "POST":
        entered_username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        user = authenticate(request, username=entered_username, password=password)
        if user is not None and user.is_active:
            login(request, user)
            return redirect(next_url or "/")
        error_message = "Identifiant ou mot de passe invalide."

    return render(
        request,
        "DHT/login.html",
        {
            "next": next_url or "/",
            "error_message": error_message,
            "entered_username": entered_username,
        },
    )


@ensure_csrf_cookie
@login_required(login_url="/login/")
def dashboard_view(request):
    """Affiche la page Suivi du tableau de bord Cold Chain Monitoring."""
    return _render_workspace(request, "suivi")


@ensure_csrf_cookie
@login_required(login_url="/login/")
def archivage_view(request):
    """Affiche la page Archivage des incidents Cold Chain Monitoring."""
    return _render_workspace(request, "archivage")


def logout_view(request):
    """Déconnecte l'utilisateur et redirige vers /login/."""
    logout(request)
    return redirect("/login/")
