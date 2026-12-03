# COLD CHAIN — Surveillance Température & Humidité (Django REST + Gmail + Telegram)

Projet universitaire IoT / Cold Chain permettant de collecter les mesures de température et d'humidité (capteur DHT11 / client HTTP), de les stocker dans une base SQLite via une API Django REST, et d'envoyer automatiquement des alertes par Gmail et Telegram lorsque la température dépasse **25 °C**.

---

## Architecture du projet

```text
Client HTTP / ESP8266 ──(POST /post/)──▶ API Django REST (DHT) ──▶ SQLite (db.sqlite3)
                                               │
                                    si temperature > 25 °C
                                       ┌───────┴───────┐
                                       ▼               ▼
                                 Gmail (SMTP)     Telegram Bot
```

### Structure des fichiers

- `manage.py` : utilitaire en ligne de commande Django.
- `projet/` : configuration principale du projet (`settings.py`, `urls.py`, `asgi.py`, `wsgi.py`).
- `DHT/` : application Django dédiée aux mesures DHT11 :
  - `models.py` : modèle `Dht11` (`temperature`, `humidity`, `date`).
  - `serializers.py` : serializer `DHT11serialize`.
  - `api.py` : vues `Dlist` (`GET /list/`) et `Dhtviews` (`POST /post/`) avec déclenchement des alertes.
  - `urls.py` : routes de l'application (`list/`, `post/`).
  - `admin.py` : enregistrement du modèle `Dht11` dans `/admin/`.
  - `tests.py` : tests unitaires mockés des seuils d'alerte (`20 °C`, `25 °C`, `30 °C`).
- `.env.example` : modèle des variables d'environnement requises.
- `requirements.txt` : dépendances Python du projet.

---

## Technologies utilisées

- **Python** (testé avec Python 3.14)
- **Django** `6.1.3`
- **Django REST Framework** `3.18.3`
- **SQLite** (base de données locale `db.sqlite3`)
- **python-dotenv** `1.2.4` (chargement des variables depuis `.env`)
- **pyTelegramBotAPI** `4.37.1` (envoi des alertes Telegram)

---

## Fonctionnalités

- **Enregistrement des mesures (`POST /post/`)** : reçoit un JSON `{"temperature": 23.5, "humidity": 55.0}`, enregistre la mesure en base avec horodatage automatique (`date`) et retourne `HTTP 201 Created`.
- **Consultation des mesures (`GET /list/`)** : retourne la liste complète des mesures au format `{"data": [...]}`.
- **Alertes automatiques (`temperature > 25 °C`)** :
  - Envoi d'un email via SMTP Gmail (`MAILERS` Django 6.1).
  - Envoi d'un message Telegram via le bot configuré.
  - Aucune alerte n'est envoyée si `temperature <= 25 °C`.
- **Interface d'administration (`/admin/`)** : consultation des mesures enregistrées.

---

## Installation et lancement (Windows PowerShell)

### 1. Créer et activer l'environnement virtuel

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Installer les dépendances

```powershell
pip install -r requirements.txt
```

### 3. Configurer les variables d'environnement

Copier `.env.example` vers `.env` à la racine du projet, puis renseigner vos valeurs :

```powershell
Copy-Item .env.example .env
```

Variables disponibles dans `.env` :

```env
DJANGO_SECRET_KEY=votre_cle_secrete_django
EMAIL_HOST_USER=votre_adresse@gmail.com
EMAIL_HOST_PASSWORD=votre_mot_de_passe_application_gmail
TELEGRAM_TOKEN=votre_token_bot_telegram
TELEGRAM_CHAT_ID=votre_chat_id_telegram
```

> **Note :** Si `DJANGO_SECRET_KEY` est laissé vide en développement local, une clé de secours par défaut est utilisée automatiquement. Ne partagez jamais votre fichier `.env`.

### 4. Appliquer les migrations et créer un administrateur (optionnel)

```powershell
python manage.py migrate
python manage.py createsuperuser
```

### 5. Lancer le serveur Django

En local uniquement :

```powershell
python manage.py runserver
```

Ou accessible sur le réseau local (pour les tests avec un ESP8266 sur le même Wi-Fi) :

```powershell
python manage.py runserver 0.0.0.0:8000
```

---

## Endpoints disponibles

| Méthode | URL | Description |
| --- | --- | --- |
| `GET` | `/list/` | Récupère toutes les mesures enregistrées (`{"data": [...]}`) |
| `POST` | `/post/` | Enregistre une mesure (`temperature`, `humidity`) et déclenche les alertes si `temperature > 25` |
| `GET` | `/admin/` | Interface d'administration Django |

---

## Vérification et tests

```powershell
python manage.py check
python manage.py test DHT -v 2
```

Les tests automatisés vérifient les cas `20 °C`, `25 °C` (aucune alerte) et `30 °C` (alerte Gmail + Telegram) à l'aide de mocks, sans envoyer de notifications réelles.
