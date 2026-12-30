# AUDIT_PROJET — Cold Chain Monitoring

Audit réalisé sur le dépôt local `C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp` (branche `main`, dernier commit `a66f2bc`) sans modification du code Python, des migrations, ni de la base SQLite.

---

## 1. Architecture actuelle

### 1.1 Arborescence vérifiée

```text
Projet_Labo_Temp/
├── .env                    # Variables d'environnement locales (ignoré par Git)
├── .env.example            # Modèle des variables d'environnement
├── .gitignore              # Exclusions Git (.env, .venv/, db.sqlite3, __pycache__/)
├── README.md               # Documentation du prototype actuel
├── requirements.txt        # Dépendances Python principales
├── manage.py               # Point d'entrée CLI Django
├── db.sqlite3              # Base SQLite locale (table DHT_dht11 : 2 mesures)
├── projet/
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings.py         # Configuration Django 6.1.3 (SQLite, DRF, MAILERS, Telegram)
│   ├── urls.py             # Routage racine (/admin/ et inclusion de DHT.urls)
│   └── wsgi.py             # Point d'entrée WSGI standard
└── DHT/
    ├── __init__.py
    ├── admin.py            # Enregistrement simple de Dht11 dans /admin/
    ├── api.py              # Endpoints REST GET /list/ et POST /post/ + alertes
    ├── apps.py             # Configuration de l'application DHT
    ├── migrations/
    │   ├── __init__.py
    │   └── 0001_initial.py # Création de la table DHT_dht11
    ├── models.py           # Modèle unique Dht11
    ├── serializers.py      # Serializer DRF DHT11serialize
    ├── tests.py            # 3 tests unitaires mockés (20 °C, 25 °C, 30 °C)
    ├── urls.py             # Routes /list/ et /post/
    └── views.py            # Vide (aucune vue HTML/template)
```

### 1.2 Flux de données actuel

```text
Client HTTP / ESP8266 ──(POST /post/)──▶ Dhtviews (CreateAPIView) ──▶ SQLite (DHT_dht11)
                                                  │
                                       si temperature > 25 °C
                                          ┌───────┴───────┐
                                          ▼               ▼
                                    Gmail (SMTP)     Telegram Bot
```

---

## 2. Fonctionnalités existantes

| Composant | État vérifié dans le code |
| --- | --- |
| **Modèle `Dht11`** (`DHT/models.py`) | Stocke `temperature` (`FloatField`), `humidity` (`FloatField`) et `date` (`DateTimeField(auto_now_add=True)`). |
| **Migrations** (`DHT/migrations/0001_initial.py`) | Synchronisées avec le modèle (`makemigrations --check --dry-run` : `No changes detected`). |
| **Serializer `DHT11serialize`** (`DHT/serializers.py`) | Expose `["id", "temperature", "humidity", "date"]` avec `id` et `date` en lecture seule. |
| **API REST** (`DHT/api.py`, `DHT/urls.py`) | `GET /list/` (`Dlist`) retourne `{"data": [...]}` ; `POST /post/` (`Dhtviews`) crée une mesure et retourne `201 Created`. |
| **Alertes Gmail & Telegram** (`DHT/api.py`, `projet/settings.py`) | Déclenchées dans `Dhtviews.perform_create()` si `temperature > 25`. Envoi SMTP Gmail via `MAILERS` (Django 6.1) et message Telegram via `telebot.TeleBot`. |
| **Administration Django** (`DHT/admin.py`) | `Dht11` enregistré avec `admin.site.register(Dht11)` sur `/admin/`. |
| **Variables d'environnement** (`projet/settings.py`, `.env.example`) | Chargées par `python-dotenv` (`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID` configurées dans `.env` ; `DJANGO_SECRET_KEY` optionnel). |
| **Tests unitaires** (`DHT/tests.py`) | `python manage.py test DHT` : 3/3 tests passent (mocks `send_mail` et `TeleBot` pour `20.0`, `25.0` et `30.0` °C). |
| **Vérification Django** | `python manage.py check` : `0 issues`. |

---

## 3. Fonctionnalités manquantes

Aucune des briques avancées du cahier des charges **Cold Chain Monitoring** n'est encore implémentée :

1. **Modélisation Multi-Réfrigérateurs et Chaîne du Froid (2–8 °C)** :
   - Aucun modèle pour représenter les réfrigérateurs / capteurs (ex. `Refrigerator` / `Device` avec identifiant, nom, localisation, seuils min/max).
   - Seuil actuel figé à `> 25 °C` au lieu de la plage `2 °C <= temperature <= 8 °C`.
2. **Gestion des incidents** :
   - Aucun modèle `Incident` (statut ouvert/fermé/archivé, dates d'ouverture/clôture, compteur ou niveau d'escalade).
   - Aucune règle garantissant **un seul incident ouvert par réfrigérateur**.
   - Aucune logique d'acquittement (**ACK**), de commentaires opérateurs ni d'archivage des incidents.
3. **Alertes hiérarchiques (Technicien / Manager / CEO)** :
   - Aucun modèle ou annuaire de destinataires par rôle/niveau d'escalade.
   - Envoi unique vers l'adresse `EMAIL_HOST_USER` et un seul `TELEGRAM_CHAT_ID`.
4. **Dashboard Web & Visualisation** :
   - Aucun template HTML, fichier CSS/JS, ni route de dashboard (`DHT/views.py` est vide ; `TEMPLATES['DIRS']` est vide).
   - Aucun graphique **Apache ECharts**.
   - Aucun endpoint dédié pour alimenter le dashboard (dernière mesure, séries temporelles filtrées, liste des incidents actifs/archivés, actions ACK/commentaire/clôture).
5. **Prédiction Random Forest à 15 minutes** :
   - Aucun module de Machine Learning, aucun modèle entraîné, et aucune dépendance ML (`scikit-learn`, `numpy`, `pandas`, `joblib`) dans `requirements.txt`.
6. **Communication ESP8266, HTTPS & Prototype MQTT** :
   - Aucun sketch Arduino/ESP8266 (`.ino`) présent dans le dépôt.
   - Aucun client/subscriber MQTT (`paho-mqtt` absent) ni configuration de topics MQTT.
7. **Déploiement PythonAnywhere** :
   - Paramètres de production absents (`STATIC_ROOT`, gestion stricte de `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, configuration HTTPS).

---

## 4. Problèmes identifiés

### 4.1 Problèmes techniques et fonctionnels

1. **Seuil métier inadapté à la chaîne du froid** (`DHT/api.py:26`) : la condition `if temperature > 25:` ne détecte ni les excursions chaudes critiques (> 8 °C) ni les risques de gel (< 2 °C).
2. **Couplage synchrone et absence de gestion d'erreurs sur les alertes** (`DHT/api.py:26-39`) : `send_mail()` et `bot.send_message()` sont appelés sans bloc `try/except` dans `perform_create()`. Une coupure réseau, un quota SMTP ou une erreur Telegram provoque une erreur HTTP 500 sur `POST /post/` alors que la mesure est déjà sauvegardée (`serializer.save()`).
3. **Absence de référence au réfrigérateur sur `Dht11`** (`DHT/models.py`) : impossible aujourd'hui d'associer une mesure à un équipement précis ou d'ouvrir un incident unique par réfrigérateur.
4. **Endpoint `GET /list/` non borné** (`DHT/api.py:11-14`) : `Dht11.objects.all()` charge et sérialise toute la table sans tri explicite (`order_by('-date')`) ni pagination/limite. À terme, cela ralentira l'API et le dashboard.
5. **Identifiant d'application en majuscules (`DHT`)** : fonctionnel actuellement, mais nécessite de conserver une cohérence stricte des imports (`DHT.*`) lors de l'ajout de nouveaux modules/templates.
6. **Fuseau horaire** (`projet/settings.py:112`) : `TIME_ZONE = 'UTC'` (les dates affichées dans l'admin/alertes seront en UTC tant qu'un fuseau local n'est pas configuré ou converti côté interface).

### 4.2 Problèmes de sécurité et de déploiement

1. **`DEBUG = True` et `ALLOWED_HOSTS = ['*']` codés en dur** (`projet/settings.py:29-31`) : acceptables uniquement en TP local, dangereux en production/HTTPS.
2. **`DJANGO_SECRET_KEY` non définie dans `.env`** : Django utilise actuellement la clé de secours `'django-insecure-dev-key-change-in-production'`.
3. **API non authentifiée** (`DHT/api.py`) : `POST /post/` et `GET /list/` n'exigent ni jeton capteur ni authentification utilisateur ; n'importe quel client sur le réseau peut injecter des mesures.
4. **Configuration Gmail & Telegram sur PythonAnywhere** : l'envoi SMTP direct ou certaines requêtes sortantes peuvent être restreints sur les comptes gratuits PythonAnywhere (à anticiper selon le type de compte).

---

## 5. Comparaison avec le cahier des charges

| Exigence du cahier des charges | Statut | État actuel dans le projet |
| --- | --- | --- |
| Surveillance température entre 2 et 8 °C | **Non conforme** | Seuil codé en dur à `> 25 °C` (`DHT/api.py`). |
| Collecte mesures DHT11 via ESP8266 | **Partiel** | Endpoint `POST /post/` prêt ; sketch ESP8266 absent du dépôt. |
| Backend Django REST | **Partiel** | Base DRF opérationnelle (`Dlist`, `Dhtviews`, `DHT11serialize`) ; endpoints incidents/dashboard/ML absents. |
| Dashboard HTML/CSS/JavaScript | **Absent** | `DHT/views.py` vide, aucun dossier `templates/` ni `static/`. |
| Graphiques Apache ECharts | **Absent** | Non intégré. |
| Gestion automatique des incidents | **Absent** | Aucun modèle ni logique d'incident. |
| Un seul incident ouvert par réfrigérateur | **Absent** | Aucun modèle réfrigérateur ni contrainte d'unicité d'incident ouvert. |
| Alertes hiérarchiques Technicien / Manager / CEO | **Absent** | Alerte simple mono-destinataire Gmail + Telegram. |
| ACK et commentaires des opérateurs | **Absent** | Non implémenté. |
| Archivage des incidents | **Absent** | Non implémenté. |
| Prédiction Random Forest à 15 minutes | **Absent** | Aucun modèle ML ni librairie `scikit-learn` installée. |
| Communication HTTPS et prototype MQTT | **Absent** | HTTP local uniquement ; aucun client `paho-mqtt`. |
| Déploiement PythonAnywhere | **Absent** | Pas de `STATIC_ROOT` ni de configuration production. |

---

## 6. Recommandations techniques

### 6.1 Faisabilité sur l'architecture actuelle

L'architecture existante (`projet/` + `DHT/` + DRF + SQLite + `python-dotenv` + `pyTelegramBotAPI`) est **saine, légère et directement extensible**. Il n'est pas nécessaire de recréer le projet :

- Conserver `DHT` comme application principale (ou y ajouter des modules clairs : `services/` pour les alertes, les incidents et la prédiction ML ; `templates/DHT/` et `static/DHT/` pour le dashboard).
- Préserver `Dht11` et les endpoints `/list/` et `/post/` pour ne pas casser la rétrocompatibilité avec les tests ou scripts existants, en ajoutant des champs optionnels (ex. `refrigerator` avec valeur par défaut ou nullable lors des futures migrations).

### 6.2 Bonnes pratiques recommandées pour la suite

1. **Modèle de données propre** :
   - Ajouter un modèle `Refrigerator` (`code` unique ex. `esp8266-001`, `name`, `min_temp=2.0`, `max_temp=8.0`).
   - Lier `Dht11` à `Refrigerator` (clé étrangère nullable ou auto-associée à un équipement par défaut pour conserver les 2 mesures existantes).
   - Créer un modèle `Incident` (`refrigerator`, `status` : `OPEN` / `ACK` / `ARCHIVED`, `escalation_level` : `1` Technicien / `2` Manager / `3` CEO, `opened_at`, `acknowledged_at`, `acknowledged_by`, `closed_at`, `notes`/historique via modèle `IncidentComment`).
   - Garantir l'unicité d'un incident actif par réfrigérateur via une contrainte conditionnelle SQLite (`UniqueConstraint(fields=['refrigerator'], condition=Q(status__in=['OPEN', 'ACK']), name='unique_open_incident_per_fridge')`) doublée d'une vérification transactionnelle dans le service d'incidents.
2. **Découplage des services** :
   - Extraire les alertes et l'ouverture/escalade d'incidents dans un service dédié (ex. `DHT/services.py`) avec gestion d'erreurs `try/except` + logging pour ne jamais bloquer la réponse `201 Created` envoyée à l'ESP8266.
3. **Sécurité & Configuration** :
   - Piloter `DEBUG`, `ALLOWED_HOSTS`, `DJANGO_SECRET_KEY`, `CSRF_TRUSTED_ORIGINS` et le mode HTTPS depuis `.env` avec des valeurs par défaut sûres pour le développement local.
   - Protéger les endpoints d'écriture opérateur (`ACK`, commentaires, archivage) par authentification session/DRF, et prévoir une clé API légère optionnelle pour l'ESP8266.
4. **Prédiction Random Forest (15 min)** :
   - Construire des features simples à partir de l'historique récent de `Dht11` (température actuelle, humidité, pente/variation sur les dernières mesures, moyenne glissante) pour entraîner un `RandomForestRegressor` (`scikit-learn`) capable d'estimer la température à `t + 15 min` et d'afficher le risque de dépassement sur le dashboard.

---

## 7. Ordre de développement proposé

1. **Étape 1 (TASK 02) — Modèles & Migrations Cold Chain** :
   - Modèles `Refrigerator`, évolution rétrocompatible de `Dht11`, `Incident`, `IncidentComment` et `AlertRecipient` (Technicien / Manager / CEO).
2. **Étape 2 — Logique métier 2–8 °C, Incidents & Escalade hiérarchique** :
   - Service de détection d'anomalie (`< 2 °C` ou `> 8 °C`), ouverture unique par réfrigérateur, escalade Technicien → Manager → CEO, envoi résilient Gmail + Telegram.
3. **Étape 3 — API REST complète (Mesures, Incidents, ACK, Commentaires, Archivage)** :
   - Endpoints JSON filtrables/paginés pour les mesures, la gestion du cycle de vie des incidents (`OPEN` → `ACK` → `ARCHIVED`) et l'historique.
4. **Étape 4 — Dashboard HTML/CSS/JS + Apache ECharts** :
   - Interface web temps réel (cartes KPI par réfrigérateur, courbes température/humidité ECharts avec bande 2–8 °C, tableau des incidents actifs/archivés, boutons ACK/commentaires).
5. **Étape 5 — Prédiction Random Forest à 15 minutes** :
   - Script/service d'entraînement et d'inférence + endpoint et affichage de la prévision sur le graphique ECharts.
6. **Étape 6 — Communication ESP8266 (HTTPS) & Prototype MQTT** :
   - Sketch ESP8266 (HTTPS vers API Django) et prototype subscriber/publisher MQTT (`paho-mqtt`).
7. **Étape 7 — Sécurisation & Déploiement PythonAnywhere** :
   - Configuration `STATIC_ROOT`, variables d'environnement de production, HTTPS, tests complets et mise en ligne.
