import os
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from DHT.models import OperatorProfile, RoleChoices
from DHT.notifications import ensure_role_groups

User = get_user_model()

DEMO_ACCOUNT_SPECS = (
    {
        "role": RoleChoices.TECHNICIAN,
        "username_env": "DEMO_TECH_USERNAME",
        "default_username": "technicien_demo",
        "email_env": "DEMO_TECH_EMAIL",
        "password_env": "DEMO_TECH_PASSWORD",
        "chat_id_env": "TELEGRAM_TECHNICIAN_CHAT_ID",
    },
    {
        "role": RoleChoices.MANAGER,
        "username_env": "DEMO_MANAGER_USERNAME",
        "default_username": "manager_demo",
        "email_env": "DEMO_MANAGER_EMAIL",
        "password_env": "DEMO_MANAGER_PASSWORD",
        "chat_id_env": "TELEGRAM_MANAGER_CHAT_ID",
    },
    {
        "role": RoleChoices.CEO,
        "username_env": "DEMO_CEO_USERNAME",
        "default_username": "ceo_demo",
        "email_env": "DEMO_CEO_EMAIL",
        "password_env": "DEMO_CEO_PASSWORD",
        "chat_id_env": "TELEGRAM_CEO_CHAT_ID",
    },
)


class Command(BaseCommand):
    help = (
        "Crée ou met à jour de façon idempotente les 3 comptes de démonstration "
        "(Technicien, Manager, CEO) à partir des variables d'environnement (.env)."
    )

    def handle(self, *args, **options):
        missing_passwords = [
            spec["password_env"]
            for spec in DEMO_ACCOUNT_SPECS
            if not (os.environ.get(spec["password_env"]) or "").strip()
        ]
        if missing_passwords:
            raise CommandError(
                "Variables de mot de passe manquantes dans .env : "
                + ", ".join(missing_passwords)
            )

        ensure_role_groups()
        role_groups = {
            role: Group.objects.get(name=role)
            for role in (RoleChoices.TECHNICIAN, RoleChoices.MANAGER, RoleChoices.CEO)
        }

        created_count = 0
        updated_count = 0

        with transaction.atomic():
            for spec in DEMO_ACCOUNT_SPECS:
                username = (
                    os.environ.get(spec["username_env"]) or spec["default_username"]
                ).strip()
                email = (os.environ.get(spec["email_env"]) or "").strip()
                password = os.environ.get(spec["password_env"]).strip()
                chat_id = (os.environ.get(spec["chat_id_env"]) or "").strip()

                user, created = User.objects.get_or_create(
                    username=username,
                    defaults={"email": email, "is_active": True},
                )
                if created:
                    created_count += 1
                else:
                    updated_count += 1
                    if email:
                        user.email = email
                    user.is_active = True

                user.set_password(password)
                user.save()

                user.groups.set([role_groups[spec["role"]]])

                profile, _ = OperatorProfile.objects.get_or_create(user=user)
                if chat_id:
                    profile.telegram_chat_id = chat_id
                    profile.save()

        self.stdout.write(
            f"Comptes de démonstration prêts : créés={created_count}, mis à jour={updated_count}"
        )
