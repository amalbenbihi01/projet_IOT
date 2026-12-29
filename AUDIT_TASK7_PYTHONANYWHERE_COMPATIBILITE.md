# AUDIT_TASK7_PYTHONANYWHERE_COMPATIBILITE — Audit local et préparation des tests de compatibilité PythonAnywhere (Python 3.13)

**Projet :** Cold Chain Monitoring  
**Chemin local :** `C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`  
**Objet :** Audit technique local en lecture seule et préparation d'une procédure de validation isolée sous **Python 3.13** sur **PythonAnywhere**, sans déploiement, sans modification du code source, sans modification du modèle IA et sans utilisation de la base réelle [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3).

> **Respect strict des contraintes :** aucune installation de Python 3.13 sur Windows, aucune modification de `.venv`, [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt), [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py), [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py), migrations ou [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) ; aucun e-mail ni message Telegram envoyé ; tâche Windows `ColdChain_Incident_Escalations` maintenue désactivée ; aucun déploiement ni commit/push Git ; aucune exécution réelle sur PythonAnywhere prétendue à ce stade.

---

## 1. Résultats de l'audit local (lecture seule)

### 1.1 Inventaire des fichiers audités (et précision de chemins)

| Élément demandé | Chemin réel vérifié dans le dépôt | Constat principal |
| --- | --- | --- |
| Dépendances | [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt) | `8` paquets épinglés (`Django==6.1.3` à `paho-mqtt==2.2.0`). |
| CLI Django | [manage.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/manage.py) | Standard ; pointe vers `projet.settings`. |
| Configuration Django | [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py) | Séparation local/production déjà implémentée (`TASK 1`) ; `load_dotenv(BASE_DIR / ".env")`. |
| Point d'entrée WSGI | [projet/wsgi.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/wsgi.py) | Standard (`DJANGO_SETTINGS_MODULE='projet.settings'`, `application = get_wsgi_application()`). |
| Service d'inférence IA | [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py) *(et non `DHT/ml/ml_service.py`)* | Chargement paresseux thread-safe avec repli sûr à `None` en cas d'erreur. |
| Entraînement IA C1 | [DHT/ml_train_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train_c1.py) *(et non `DHT/ml/ml_train_c1.py`)* | Script hors-ligne uniquement ; contient un chemin CSV Windows par défaut (`C:\Users\pc\Downloads\cold_chain (1).csv`). |
| Artefact IA C1 | [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) | `1 867 705` octets (`1,78 MiB`), `SHA256` vérifié ; produit avec `scikit-learn 1.10.0`, `pandas 3.1.2`, `numpy 2.5.5`, `joblib 1.6.0` sous `Python 3.14.0`. |
| Migrations Django | `DHT/migrations/0001_*.py` à `0004_*.py` | `4` migrations cohérentes (`0001_initial`, `0002` renommage/création, `0003` data migration, `0004` contraintes/index). |
| Tests automatisés | [DHT/tests.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py) | `13` classes de tests (`75` méthodes `def test_...`), incluant `PredictionC1IntegrationTests` et les tests MQTT/notifications/sécurité. |
| Notifications Gmail / Telegram | [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py) et [check_incident_escalations.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/check_incident_escalations.py) | Utilisent `send_mail()` (via `MAILERS` Django `6.1` → `smtp.gmail.com:587`) et `telebot.TeleBot(...).send_message(...)`. |
| Code MQTT | [DHT/mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/mqtt_subscriber.py), [run_mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/run_mqtt_subscriber.py), [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py) | Prototype local utilisant `paho.mqtt.client` (`CallbackAPIVersion.VERSION2`). |

### 1.2 Dépendances : obligatoires, scientifiques, transitives et non web

- **Dépendances obligatoires pour le socle web, API et notifications :**
  - `Django==6.1.3` (framework web, ORM SQLite, admin, `MAILERS` natif Django `6.1`)
  - `djangorestframework==3.18.3` (endpoints `/post/` et `/api/...`)
  - `python-dotenv==1.2.4` (chargement `.env` dans `projet/settings.py`)
  - `pyTelegramBotAPI==4.37.1` (importé au niveau module par `DHT/notifications.py`, requis par les escalades/notifications et les tests)
- **Dépendances scientifiques nécessaires à l'inférence IA C1 au runtime web :**
  - Parce que [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L17) importe `predict_temperature_15m` depuis [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py) dès le démarrage WSGI :
    - `joblib==1.6.0`
    - `pandas==3.1.2`
    - `scikit-learn==1.10.0` (requis pour désérialiser `RandomForestRegressor`)
  - **Dépendances transitives majeures constatées dans `.venv` (`Python 3.14.0`) :**
    - `numpy==2.5.5`, `scipy==1.18.1`, `threadpoolctl==3.8.0`, `python-dateutil==4.0.0`, `tzdata==2026.6`, `requests==2.34.2`, `urllib3==2.8.0`, `certifi==2026.10.23`, `aiohttp==3.14.5`, `sqlparse==0.6.1`, `asgiref==3.13.0`.
- **Dépendances inutiles pour le fonctionnement web sur PythonAnywhere :**
  - `paho-mqtt==2.2.0` : inutile pour l'application web WSGI, le dashboard, l'API REST ou les notifications sur PythonAnywhere (où le port MQTT est bloqué). **Toutefois**, `DHT/tests.py` (`MqttSubscriberStep4Tests`, lignes `2165+`) importe `DHT/mqtt_subscriber.py` qui importe `paho.mqtt.client` : `paho-mqtt` reste donc nécessaire pour exécuter la suite complète des `75` tests.
  - Les anciens fichiers V1 ([DHT/ml_features.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features.py), [DHT/ml_train.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train.py), `DHT/ml/rf_temp_15m.joblib` de `1 686 798` octets) et le script hors-ligne [DHT/ml_train_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train_c1.py) ne sont **pas exécutés par le serveur web**, mais n'ajoutent pas de dépendance pip supplémentaire à [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt).

### 1.3 Chemins de fichiers utilisés par Django

- `BASE_DIR` : `Path(__file__).resolve().parent.parent` (portatif Linux/Windows)
- Fichier `.env` : `BASE_DIR / ".env"`
- Base SQLite : `BASE_DIR / 'db.sqlite3'`
- Fichiers statiques collectés : `STATIC_URL = '/static/'` et `STATIC_ROOT = BASE_DIR / 'staticfiles'`
- Artefact IA C1 : `ML_MODEL_C1_PATH = BASE_DIR / 'DHT' / 'ml' / 'rf_temp_15m_c1.joblib'`
- **Point d'attention hors runtime web :** [DHT/ml_train_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train_c1.py#L25) référence `DEFAULT_CSV_PATH = Path(r"C:\Users\pc\Downloads\cold_chain (1).csv")` uniquement en valeur par défaut d'argument CLI (`--csv`), ce qui n'impacte ni Django ni l'inférence C1.

### 1.4 Variables d'environnement obligatoires et optionnelles

- **Variables de configuration Django (`projet/settings.py`) :**
  - `DJANGO_DEBUG` (défaut `True` ; mettre `False` en production)
  - `DJANGO_SECRET_KEY` (**obligatoire et non vide**, sans préfixe `django-insecure-`, dès que `DJANGO_DEBUG=False`, sinon `ImproperlyConfigured`)
  - `DJANGO_ALLOWED_HOSTS` (défaut `127.0.0.1,localhost` ; en prod : `<utilisateur>.pythonanywhere.com`)
  - `DJANGO_CSRF_TRUSTED_ORIGINS` (défaut vide ; en prod HTTPS : `https://<utilisateur>.pythonanywhere.com`)
  - `DJANGO_HTTPS_ENABLED` (défaut `False` ; en prod HTTPS : `True`)
  - `DJANGO_SECURE_HSTS_SECONDS` (défaut `0`)
- **Variables Gmail, Telegram et métier :**
  - Email Gmail (`MAILERS` Django `6.1` → `smtp.gmail.com:587`, TLS) : `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, et en fallback `EMAIL_TECHNICIAN`, `EMAIL_MANAGER`, `EMAIL_CEO`
  - Telegram : `TELEGRAM_TOKEN`, `TELEGRAM_TECHNICIAN_CHAT_ID`, `TELEGRAM_MANAGER_CHAT_ID`, `TELEGRAM_CEO_CHAT_ID` (`TELEGRAM_CHAT_ID` est lu dans `settings.py` mais `notifications.py` utilise les 3 variables par rôle)
  - Fréquence nominale IA : `MEASUREMENT_INTERVAL_MINUTES` (défaut `20`, minimum `1`)
  - MQTT (prototype local) : `MQTT_BROKER_HOST` (`127.0.0.1`), `MQTT_BROKER_PORT` (`1883`), `MQTT_TOPIC` (`coldchain/measurements`), `MQTT_QOS` (`0`), `MQTT_KEEPALIVE` (`60`), `MQTT_CLIENT_ID` (`coldchain-django-subscriber`).

### 1.5 Dépendances à des services externes

- **Gmail SMTP (`smtp.gmail.com:587`, `STARTTLS`) :** autorisé par exception officielle sur PythonAnywhere (même en offre gratuite) avec mot de passe d'application, mais **non testé en réel sans mock** dans le projet à ce jour.
- **Telegram Bot API (`api.telegram.org`, HTTPS `443`) :** autorisé sur l'allowlist officielle PythonAnywhere, mais sujet à de possibles latences / erreurs `503` sur offre gratuite selon la documentation PythonAnywhere.
- **CDN ECharts (`cdn.jsdelivr.net`, dans [dashboard.html](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/templates/DHT/dashboard.html#L8)) :** chargé côté navigateur client (aucun appel sortant depuis PythonAnywhere).
- **Broker Mosquitto (`MQTT_BROKER_HOST:1883`) :** incompatible avec l'hébergement PythonAnywhere (ports non-HTTP bloqués).

### 1.6 Contraintes particulières du modèle IA C1

1. **Règles strictes d'inférence ([DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py#L95-L150)) :**
   - Exige les **2 dernières mesures** (`curr`, `prev`) d'un réfrigérateur `is_active=True`.
   - Exige des valeurs finies et un écart exact `dt_minutes in {1.0, 5.0, 10.0, 20.0}` (`delta_seconds > 0`). Toute autre cadence ou mesure manquante renvoie `None`.
   - Les `9` caractéristiques attendues dans l'ordre exact sont : `temperature_t`, `humidity_t`, `hour`, `minute`, `dt_minutes`, `temp_delta`, `hum_delta`, `temp_rate_per_min`, `hum_rate_per_min`.
2. **Sensibilité binaire du `.joblib` :**
   - L'artefact `rf_temp_15m_c1.joblib` a été sérialisé avec `scikit-learn==1.10.0`, `numpy==2.5.5`, `pandas==3.1.2`, `joblib==1.6.0` sous `Python 3.14.0`.
   - Son chargement sous `Python 3.13` sur Linux (`manylinux`) doit être **testé réellement** : en cas d'incompatibilité de wheel ou de désérialisation, [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py#L70-L78) capture l'exception et renvoie `None` sans bloquer l'application web.

---

## 2. Version Python cible

- **Environnement local actuel (intact) :** `Python 3.14.0` (`.venv`), plus `Python 3.10` secondaire (incompatible car `Django==6.1.3`, `scikit-learn==1.10.0`, `numpy==2.5.5`, `scipy==1.18.1` requièrent `Python >= 3.12`).
- **Version Python cible sur PythonAnywhere :** **Python `3.13`** (disponible sur l'image système officielle `innit` de PythonAnywhere sous `python3.13`).
- **Statut actuel de validation sous Python `3.13` :** **`EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE`** (Python `3.13` étant absente du poste Windows lors de `TASK 6`).

---

## 3. Quota et espace disque réellement constatés, si communiqués

- **Quota et espace libre sur le compte PythonAnywhere :** **non communiqués / non mesurés à ce stade (`EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE`)**.
  - **Règle impérative :** ne pas supposer un quota de `512 MiB` — relever d'abord le quota réel dans l'interface PythonAnywhere (*Dashboard* / *Account* / *Files*) et l'occupation disque réelle en Bash avant toute installation.
- **Références locales mesurées en lecture seule (sur Windows, à titre d'ordre de grandeur) :**
  - `.venv` (`Python 3.14.0` avec `requirements.txt` installé) : **`363,64 MiB`**
  - Code du projet hors `.venv`, `.git` et dossiers `.tmp_*` : **`4,77 MiB`** (dont `3,39 MiB` pour les deux fichiers `.joblib` dans `DHT/ml/`).
  - Un pic temporaire supérieur à `364 MiB` est probable pendant `pip install` lors de l'extraction de `scikit-learn`, `scipy`, `numpy` et `pandas`.

---

## 4. Commandes exactes à exécuter sur PythonAnywhere (procédure isolée pas-à-pas)

> **Précaution préalable sur l'envoi des fichiers vers `~/coldchain_compat_test` :**
> Le dépôt local Windows contient des modifications non commitées par rapport au dernier commit Git (`a66f2bc`), notamment les évolutions de sécurisation (`TASK 1`–`2`). Pour tester le code **réel et à jour** sur PythonAnywhere sans exposer de secrets ni de base réelle :
> - créez sur votre poste une archive propre (ex. `.zip`) **en excluant strictement** `.env`, `db.sqlite3`, `db.sqlite3.*`, `.venv/`, `.git/`, `.tmp_*`, `__pycache__/`, `staticfiles/`,
> - ou utilisez un dépôt Git à jour après commit explicite de vos changements (sans `.env` ni `db.sqlite3`).

### Étape 0 — Vérifications initiales et garde-fous (ARRÊT si anomalie)

Ouvrir une console **Bash** sur PythonAnywhere et exécuter :

```bash
# 1. Vérifier la disponibilité de Python 3.13 et l'image système
which python3.13 && python3.13 --version || echo "STOP: Python 3.13 indisponible"

# 2. Vérifier l'occupation disque actuelle dans le compte
du -hs /tmp ~/.[!.]* ~/* 2>/dev/null | sort -h
df -h ~

# 3. Vérifier l'absence de collision avant de créer venv ou dossier de test
ls -la ~/venvs/coldchain_test313 ~/.virtualenvs/coldchain_test313 ~/coldchain_compat_test 2>/dev/null || echo "OK: aucun dossier de test existant ne sera écrase"
```

**Conditions d'arrêt immédiat avant l'étape 1 :**
- `python3.13` absent ou erreur `command not found` (vérifier si l'image du compte doit être passée sur `innit`).
- Le quota réel affiché dans l'onglet *Files / Account* de PythonAnywhere laisse moins de **`450–500 MiB` disponibles** (risque d'échec `Disk quota exceeded` avec `pandas` + `scikit-learn` + `scipy` + `numpy`).
- `~/venvs/coldchain_test313` ou `~/coldchain_compat_test` existe déjà (choisir un autre nom ou arrêter sans rien supprimer).

---

### Étape 1 — Préparation de l'environnement et de la copie isolée

Après avoir téléversé/extrait l'archive propre du projet dans `~/coldchain_compat_test` :

```bash
# Créer le virtualenv isolé Python 3.13 (hors ~/.virtualenvs de production éventuel)
mkdir -p ~/venvs
python3.13 -m venv ~/venvs/coldchain_test313
source ~/venvs/coldchain_test313/bin/activate
python --version
pip --version

# Se placer dans la copie isolée et vérifier l'absence stricte de secrets et de base réelle
cd ~/coldchain_compat_test
test ! -e .env && test ! -e db.sqlite3 && test ! -e db.sqlite3.backup-before-0002 && echo "OK: copie propre sans .env ni db.sqlite3" || echo "STOP: fichier sensible detecte, arret immediat"
```

**Condition d'arrêt immédiat :** si `.env` ou `db.sqlite3` apparaît dans `~/coldchain_compat_test`, **supprimer le dossier de test ou arrêter** avant toute commande Django.

---

### Étape 2 — Test A : Installation des dépendances (`requirements.txt`)

```bash
cd ~/coldchain_compat_test
source ~/venvs/coldchain_test313/bin/activate

# Installer exactement les versions épinglées sans cache pip (économise le disque)
pip install --no-cache-dir -r requirements.txt

# Contrôler la cohérence transitive et noter les versions exactes installées
pip check
pip list

# Mesurer l'empreinte disque réelle après installation
du -sh ~/venvs/coldchain_test313 ~/coldchain_compat_test
du -hs /tmp ~/.[!.]* ~/* 2>/dev/null | sort -h
```

**Condition d'arrêt immédiat :** si `pip install` échoue (erreur de compilation, absence de wheel `Python 3.13`, conflit de dépendances ou `Disk quota exceeded`), **ne pas modifier `requirements.txt`** ; copier intégralement le message d'erreur et arrêter.

---

### Étape 3 — Test B : Vérification Django sur base de test uniquement

```bash
cd ~/coldchain_compat_test
source ~/venvs/coldchain_test313/bin/activate

# 1. Vérification locale simulée (sans .env, sans toucher à aucune base réelle)
DJANGO_DEBUG=True \
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost \
DJANGO_HTTPS_ENABLED=False \
python manage.py check

# 2. Vérification des migrations (lecture seule, aucune base écrite)
DJANGO_DEBUG=True \
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost \
DJANGO_HTTPS_ENABLED=False \
python manage.py makemigrations --check --dry-run

# 3. Exécution des 75 tests automatisés (Django crée automatiquement une base SQLite temporaire isolée)
DJANGO_DEBUG=True \
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost \
DJANGO_HTTPS_ENABLED=False \
python manage.py test

# 4. Vérification check --deploy avec variables factices en mémoire uniquement (clé jetable non enregistrée)
DJANGO_DEBUG=False \
DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')" \
DJANGO_ALLOWED_HOSTS=compat-test.pythonanywhere.com \
DJANGO_CSRF_TRUSTED_ORIGINS=https://compat-test.pythonanywhere.com \
DJANGO_HTTPS_ENABLED=True \
DJANGO_SECURE_HSTS_SECONDS=0 \
python manage.py check --deploy

# Vérifier qu'aucun fichier db.sqlite3 n'a été créé
test ! -e db.sqlite3 && echo "OK: aucune base db.sqlite3 creee"
```

---

### Étape 4 — Test C : Vérification du modèle IA C1 (`rf_temp_15m_c1.joblib`)

```bash
cd ~/coldchain_compat_test
source ~/venvs/coldchain_test313/bin/activate

# 1. Vérifier le chargement binaire et les versions scientifiques exactes (aucune écriture BDD)
DJANGO_DEBUG=True \
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost \
python - << 'EOF'
import os
from datetime import datetime, timezone, timedelta
import django
import joblib
import numpy as np
import pandas as pd
import sklearn

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "projet.settings")
django.setup()

from DHT.ml_features_c1 import FEATURE_NAMES, compute_c1_features_from_pair
from DHT.ml_service import clear_c1_model_cache, load_c1_artifact

clear_c1_model_cache()
artifact = load_c1_artifact()
assert artifact is not None, "Echec chargement artefact C1"

print("Runtime sklearn:", sklearn.__version__, "| Artefact:", artifact.get("sklearn_version"))
print("Runtime pandas :", pd.__version__, "| Artefact:", artifact.get("pandas_version"))
print("Runtime numpy  :", np.__version__, "| Artefact:", artifact.get("numpy_version"))
print("Runtime joblib :", joblib.__version__, "| Artefact:", artifact.get("joblib_version"))
print("Features:", artifact.get("feature_names"))
print("Frequencies:", artifact.get("frequencies_minutes"))

# Prédiction déterministe sur vecteur synthétique conforme aux 9 features (dt = 20 min)
t_curr = datetime(2026, 1, 15, 10, 20, tzinfo=timezone.utc)
t_prev = t_curr - timedelta(minutes=20)
vec = compute_c1_features_from_pair(t_prev, 4.5, 50.0, t_curr, 4.8, 51.0)
X = pd.DataFrame([vec], columns=FEATURE_NAMES)
pred = float(artifact["model"].predict(X)[0])
print("Prediction test C1 (+15 min, synthetique):", round(pred, 4))
EOF

# 2. Exécuter les tests d'intégration C1 Django (base de test isolée)
DJANGO_DEBUG=True \
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost \
python manage.py test DHT.tests.PredictionC1IntegrationTests
```

---

### Étape 5 — Test D : Notifications Gmail & Telegram (imports et config uniquement, AUCUN envoi)

```bash
cd ~/coldchain_compat_test
source ~/venvs/coldchain_test313/bin/activate

DJANGO_DEBUG=True \
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost \
python - << 'EOF'
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "projet.settings")
django.setup()

from django.core.mail import get_connection
import telebot
from DHT import notifications

conn = get_connection()
print("Backend email:", type(conn).__name__)
print("SMTP host/port/tls:", getattr(conn, "host", None), getattr(conn, "port", None), getattr(conn, "use_tls", None))
print("pyTelegramBotAPI TeleBot ok:", hasattr(telebot, "TeleBot"))
print("Escalation rules:", notifications.ESCALATION_RULES)
print("Aucun envoi Gmail/Telegram execute.")
EOF
```

---

### Étape 6 — Test E : Code MQTT (imports et instantiation client uniquement, AUCUN broker)

```bash
cd ~/coldchain_compat_test
source ~/venvs/coldchain_test313/bin/activate

DJANGO_DEBUG=True \
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost \
python - << 'EOF'
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "projet.settings")
django.setup()

import paho.mqtt.client as mqtt
from DHT import mqtt_subscriber
from DHT.management.commands.run_mqtt_subscriber import Command as MqttCommand

client = mqtt_subscriber.build_mqtt_client()
print("paho-mqtt client class:", type(client).__name__)
print("MQTT command class ok:", MqttCommand is not None)
print("Aucune connexion Mosquitto tentee.")
EOF

# Contrôle final d'intégrité de la copie de test
test ! -e .env && test ! -e db.sqlite3 && echo "OK: aucun secret ni base reelle dans ~/coldchain_compat_test"
```

---

## 5. Résultats réels des tests

**Aucune commande n'a encore été exécutée sur PythonAnywhere à cette étape.**  
Conformément aux règles strictes, aucun résultat PythonAnywhere n'est simulé ni inventé :

| Bloc de test | Statut | Détail factuel |
| --- | --- | --- |
| Disponibilité Python `3.13` & quota compte | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** | À relever lors de l'Étape 0 sur PythonAnywhere. |
| Test A — `pip install -r requirements.txt` (`Py 3.13`) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** | Compatibilité théorique `Requires-Python` vérifiée localement (`>=3.12`), installation Linux à prouver. |
| Test B — `check`, `makemigrations`, `75 tests`, `check --deploy` | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** | Validé localement sous `Python 3.14.0` (`75/75`), non exécuté sous `Python 3.13`. |
| Test C — Chargement & prédiction IA C1 (`.joblib`) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** | Inspecté sous `Python 3.14.0` ; compatibilité pickle/scikit-learn à prouver sous `Python 3.13`. |
| Test D — Imports/config Gmail & Telegram (sans envoi) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** | Inspecté localement (`MAILERS` Django `6.1` + `pyTelegramBotAPI 4.37.1`). |
| Test E — Imports/compatibilité MQTT (sans broker) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** | Inspecté localement (`paho-mqtt 2.2.0`) ; broker impossible sur PythonAnywhere. |

---

## 6. Compatibilité Django

| Aspect Django | Statut | Justification vérifiée |
| --- | --- | --- |
| `Django==6.1.3` & `DRF==3.18.3` | **PARTIEL** *(en attente `Py 3.13`)* | `Django 6.1.3` déclare `Python >=3.12` (compatible `3.13`) ; validation réelle en Bash PythonAnywhere requise. |
| [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py) (`TASK 1` sécurisation) | **CONFORME** | `DJANGO_DEBUG`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_HTTPS_ENABLED`, `SECURE_PROXY_SSL_HEADER`, `STATIC_ROOT` sont prêts pour HTTPS PythonAnywhere sans casser le local. |
| [projet/wsgi.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/wsgi.py) & [manage.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/manage.py) | **CONFORME** | Standard ; PythonAnywhere utilisera le fichier WSGI du panneau *Web* pointant vers `projet.wsgi` (avec chargement `.env`). |
| Migrations `DHT/migrations/0001..0004` | **CONFORME** | Chaîne de migrations autonome et compatible SQLite sur base vierge. |
| Automatisation `check_incident_escalations` sur PythonAnywhere | **PARTIEL / NON CONFORME en offre gratuite** | La commande CLI est compatible, mais une offre gratuite PythonAnywhere n'autorise qu'**1 tâche planifiée par jour** (paliers `+1 h` / `+2 h` non respectés sans offre payante / *Always-On task*). |

---

## 7. Compatibilité des dépendances

| Dépendance | Version | Rôle | Statut local / théorique Python 3.13 | Validation réelle sur PythonAnywhere |
| --- | --- | --- | --- | --- |
| `Django` | `6.1.3` | Web, ORM, Admin, `MAILERS` | **CONFORME** (`Requires-Python >=3.12`) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** |
| `djangorestframework` | `3.18.3` | API REST | **CONFORME** (`>=3.10`) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** |
| `pyTelegramBotAPI` | `4.37.1` | Notifications Telegram | **CONFORME** (`>=3.11`) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** |
| `python-dotenv` | `1.2.4` | Chargement `.env` | **CONFORME** (`>=3.10`) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** |
| `pandas` | `3.1.2` | Features & inférence C1 | **PARTIEL** (`>=3.11`, wheel binaire lourd) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** |
| `scikit-learn` | `1.10.0` | Modèle `RandomForestRegressor` | **PARTIEL** (`>=3.12`, wheel binaire lourd) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** |
| `joblib` | `1.6.0` | Chargement `.joblib` | **CONFORME** (`>=3.10`) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** |
| `paho-mqtt` | `2.2.0` | Prototype subscriber MQTT & tests | **PARTIEL** (`>=3.9`, inutile côté web PA) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** |
| `numpy` / `scipy` *(transitives)* | `2.5.5` / `1.18.1` | Pile scientifique `scikit-learn` | **PARTIEL** (`>=3.12`, poids disque majeur) | **EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE** |

---

## 8. Compatibilité du modèle IA

- **Artefact inspecté :** [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) (`1 867 705` octets, `RandomForestRegressor`, protocole `C1_multi_frequency`, fréquences `{1, 5, 10, 20}` min, `9` features).
- **Statut actuel sous Python `3.13` :** **`EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE`**.
- **Risque technique identifié :** le modèle a été entraîné sous `Python 3.14.0` avec `scikit-learn==1.10.0`, `numpy==2.5.5`, `pandas==3.1.2`, `joblib==1.6.0`. Même avec les mêmes versions pip sur Python `3.13`, un changement d'ABI/pickle entre `Python 3.14` et `Python 3.13` ou un décalage de version transitive doit être vérifié par l'Étape 4 (`load_c1_artifact()` + `predict()`).
- **Résilience de l'application :** même en cas d'échec de chargement, [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py) renvoie `None` sans faire échouer `/api/dashboard/` ni le tableau de bord web (**`PARTIEL`** tant que non validé sous `3.13`).

---

## 9. Limites de MQTT sur PythonAnywhere

- **Statut MQTT sur PythonAnywhere :** **`NON CONFORME`** (pour hébergement broker ou exécution sur offre gratuite) et **`NON TESTABLE`** en connexion réseau réelle sur cette plateforme sans offre dédiée et broker externe.
- **Limites techniques exactes de la plateforme PythonAnywhere :**
  1. **Aucun port TCP entrant non-HTTP/HTTPS :** PythonAnywhere n'expose que les ports `80` et `443` pour les applications web WSGI. Il est **impossible d'héberger un broker Mosquitto (`1883` / `8883`)** sur PythonAnywhere.
  2. **Connexions sortantes filtrées (offre gratuite) :** sur un compte gratuit, seules les requêtes HTTP/HTTPS via le proxy sortant vers l'*allowlist* sont autorisées ; les sockets TCP brutes sur port `1883`/`8883` sont bloquées.
  3. **Absence de processus persistant gratuit :** l'exécution continue de `python manage.py run_mqtt_subscriber` exige une *Always-On task* (offre payante) et un broker MQTT externe accessible sur Internet.
- **Conséquence pour les tests :** l'Étape 6 sur PythonAnywhere ne doit vérifier **que l'importation et l'instanciation locale du client `paho-mqtt`** (`build_mqtt_client()`), sans tenter de démarrer Mosquitto ni d'ouvrir de socket réseau. La voie cible pour l'ESP8266 sur PythonAnywhere reste `POST /post/` en HTTPS.

---

## 10. Points bloquants et recommandations

### Points bloquants ou risques majeurs identifiés

1. **Poids disque de la pile IA face au quota PythonAnywhere :** `.venv` pèse **`363,64 MiB`** sur Windows ; si votre compte PythonAnywhere dispose d'un quota limité (par exemple `512 MiB` en offre gratuite), l'installation de `pandas` + `scikit-learn` + `scipy` + `numpy` peut saturer le quota pendant ou après `pip install` (`NON CONFORME` au déploiement si espace libre insuffisant).
2. **Absence de validation réelle de `scikit-learn==1.10.0` / `pandas==3.1.2` / `numpy==2.5.5` et du `.joblib` sous Python `3.13` :** reste **`EN ATTENTE D'EXÉCUTION SUR PYTHONANYWHERE`**.
3. **Modifications locales non commitées dans le dépôt Git :** le dépôt local a des fichiers modifiés/non suivis (`projet/settings.py`, `.env.example`, `.gitignore`, nouveaux fichiers `DHT/...`). Cloner un dépôt distant non à jour sur PythonAnywhere testerait une ancienne version sans les sécurisations `TASK 1`–`2`.
4. **Planification des escalades (`+1 h` / `+2 h`) :** incompatible avec le quota d'une seule tâche quotidienne en offre gratuite PythonAnywhere.

### Recommandations concrètes (dans le strict respect du cahier des charges)

1. **Exécuter l'Étape 0 avant tout `pip install`** sur PythonAnywhere pour connaître le **quota réel** du compte et l'espace libre exact.
2. **Transférer vers `~/coldchain_compat_test` une copie propre du code à jour** (excluant impérativement `.env`, `db.sqlite3*`, `.venv`, `.tmp_*`), puis exécuter séquentiellement les Étapes `1` à `6` et noter les sorties exactes.
3. **Si `pip install` ou le chargement `.joblib` échoue sur PythonAnywhere** : documenter l'erreur exacte (quota disque, wheel manquant ou incompatibilité pickle) avant toute décision technique (upgrade quota, réentraînement dans Python `3.13`, ou révision ciblée autorisée ultérieurement).
4. **Conserver l'environnement local intact** jusqu'à réception des résultats réels de PythonAnywhere.

---

### Confirmation d'intégrité locale

Après création du présent rapport [AUDIT_TASK7_PYTHONANYWHERE_COMPATIBILITE.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_TASK7_PYTHONANYWHERE_COMPATIBILITE.md) :
- Aucun fichier source existant, aucun paramètre Django, aucune migration, aucun fichier `.env` ni [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt) n'ont été modifiés.
- `.venv` (`Python 3.14.0`, `363,64 MiB`) n'a subi aucune modification ; Python `3.13` n'a pas été installé sur Windows.
- [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) (`SHA256` : `7FD7C6E979DF81306D9A0A57A4C3A8E65873FD1EE695E9349D942D736A0EDFB5`) et [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) (`SHA256` : `B14172EAEA7A16CD50C30F36D2C82E5C95EB5BB3200827193AA4A7898B826C82`) sont strictement intacts.
- Aucune notification Gmail/Telegram envoyée ; tâche Windows `ColdChain_Incident_Escalations` toujours désactivée ; aucun commit/push/déploiement effectué.
