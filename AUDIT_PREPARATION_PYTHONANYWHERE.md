# AUDIT_PREPARATION_PYTHONANYWHERE — Audit technique de préparation au déploiement HTTPS sur PythonAnywhere

Audit technique strictement en lecture seule évaluant la préparation réelle du projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`) en vue d'un futur déploiement **HTTPS** sur **PythonAnywhere**, en s'appuyant sur l'état vérifié du dépôt (`TASK 1` à `TASK 4`, tâche Windows désactivée) et sur la documentation officielle [PythonAnywhere Help](https://help.pythonanywhere.com/).

> **Contraintes strictes respectées :** audit en lecture seule uniquement, aucun fichier existant modifié, `.env` et [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) inchangées, aucune dépendance installée, aucune migration ni déploiement lancés, aucune notification réelle envoyée, tâche Windows `ColdChain_Incident_Escalations` maintenue `Disabled`, aucun secret affiché, aucun commit/push Git.

---

## 1. Résumé exécutif

Le socle Django du projet (**Cold Chain Monitoring**) est **largement préparé côté configuration web** grâce aux travaux de `TASK 1` à `TASK 3` : séparation environnement local/production par variables `.env`, protection de `DJANGO_SECRET_KEY`, support du proxy TLS (`SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')`), cookies sécurisés, `CSRF_TRUSTED_ORIGINS`, `STATIC_ROOT` et préservation du dashboard (`CSRF_COOKIE_HTTPONLY = False`).

En revanche, **plusieurs écarts structurels et limites d'hébergement PythonAnywhere empêchent un déploiement immédiat tel quel** :
1. **Écart de version Python (`3.14.0` local vs `3.13` max supportée sur PythonAnywhere) :** les images système officielles PythonAnywhere ne supportent pas encore Python `3.14` (elles supportent jusqu'à `3.13`), et la désérialisation de l'artefact IA [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) ainsi que l'installation de `pandas==3.1.2` / `scikit-learn==1.10.0` / `numpy==2.5.5` devront être vérifiées ou réentraînées dans l'environnement Python `3.13` du serveur.
2. **Limites des tâches planifiées PythonAnywhere :** sur un compte gratuit, une tâche planifiée ne tourne **qu'une fois par jour** (et sur un compte payant, au mieux une fois par heure en tâche planifiée standard, ou en continu via une *Always-On task*). Le déclenchement **chaque minute** de `check_incident_escalations` (paliers `+1 h` et `+2 h`) n'est donc **pas disponible en tâche planifiée gratuite**.
3. **Incompatibilité du broker MQTT sur PythonAnywhere :** PythonAnywhere n'ouvre aucun port TCP entrant autre que HTTP/HTTPS (`80`/`443`). Mosquitto et le subscriber MQTT restent donc **strictement limités au prototype local** ; la voie cible ESP8266 sur PythonAnywhere est exclusivement **REST HTTPS (`POST /post/`)**.
4. **Validation Gmail SMTP réelle & quota disque (`512 MiB` gratuit) :** Gmail SMTP (`smtp.gmail.com:587`) et `api.telegram.org` figurent dans les exceptions/allowlists officielles de PythonAnywhere, mais l'envoi Gmail réel n'a jamais été testé sans mock et la taille du virtualenv avec la pile ML (`pandas` + `scikit-learn` + `scipy` + `numpy`) doit être surveillée face au quota gratuit de `512 MiB`.

---

## 2. État actuel du projet (vérifié en lecture seule)

- **Environnement local vérifié :** `Python 3.14.0`, `Django 6.1.3`, `djangorestframework 3.18.3`, `pyTelegramBotAPI 4.37.1`, `python-dotenv 1.2.4`, `pandas 3.1.2`, `scikit-learn 1.10.0`, `joblib 1.6.0`, `paho-mqtt 2.2.0` (`numpy 2.5.5`, `scipy 1.18.1` en dépendances transitives).
- **Fichiers cœur Django :** [manage.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/manage.py), [projet/wsgi.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/wsgi.py), [projet/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/urls.py), [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py), [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt), [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example), [`.gitignore`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.gitignore).
- **Base de données locale :** [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) (`SHA256` : `7FD7C6E979DF81306D9A0A57A4C3A8E65873FD1EE695E9349D942D736A0EDFB5`, `4` migrations `DHT` appliquées, `2` mesures historiques, `0` incident, `4` utilisateurs actifs, `3` groupes de rôles + `dev`).
- **Tâche Windows locale :** `ColdChain_Incident_Escalations` maintenue à l'état `Disabled` (`Enabled = False`).
- **État Git :** dernier commit `a66f2bc`, modifications locales non commitées (nécessaires à commiter proprement avant déploiement via Git sur PythonAnywhere) et dossiers temporaires de tests locaux (`.tmp_mqtt_test/`, `.tmp_incident_test/`, `.tmp_task4_test/`).

---

## 3. Analyse de compatibilité PythonAnywhere

| Composant | État local | Compatibilité PythonAnywhere (selon `help.pythonanywhere.com`) | Action / Remarque |
| --- | --- | --- | --- |
| **Version Python** | `Python 3.14.0` | **NON CONFORME / À ADAPTER** | PythonAnywhere supporte jusqu'à **Python `3.13`** (image *innit*) ; Python `3.14` n'est pas encore supportée en production. Créer le virtualenv serveur en Python `3.13` (ou `3.12`) et tester toutes les bibliothèques sous cette version avant mise en ligne. |
| **`Django==6.1.3` & `DRF==3.18.3`** | `6.1.3` / `3.18.3` | **PARTIELLEMENT COMPATIBLE (À VÉRIFIER)** | Django `6.1.x` nécessite Python `3.12+` (compatible `3.13`), mais les versions épinglées exactes dans `requirements.txt` (`pandas==3.1.2`, `scikit-learn==1.10.0`) doivent disposer de *wheels* compatibles Python `3.13` sur PythonAnywhere sans dépasser le quota disque/RAM de compilation. |
| **Modèle IA C1 (`rf_temp_15m_c1.joblib`)** | `1 867 705` octets (`scikit-learn 1.10.0` / `Py 3.14`) | **À VÉRIFIER / RÉENTRAÎNER SI BESOIN** | Un fichier `.joblib` peut être sensible aux écarts de version Python/Scikit-learn/NumPy. En cas d'échec, [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py#L70-L78) isole l'erreur et renvoie `None` sans bloquer le dashboard ; un réentraînement via `ml_train_c1.py` directement sur le serveur règlerait l'incompatibilité. |
| **WSGI ([projet/wsgi.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/wsgi.py))** | Standard Django | **COMPATIBLE (configuration serveur requise)** | PythonAnywhere utilise un fichier dédié `/var/www/<user>_pythonanywhere_com_wsgi.py` qui doit ajouter `/home/<user>/<projet>` à `sys.path`, charger `.env` avec `load_dotenv(...)`, définir `DJANGO_SETTINGS_MODULE='projet.settings'` et importer `get_wsgi_application()`. |
| **`manage.py` & structure projet** | Standard (`projet/`, `DHT/`) | **COMPATIBLE** | Structure racine propre (`manage.py` au même niveau que `projet/` et `DHT/`). |
| **Quota disque (offre gratuite)** | `requirements.txt` + `.joblib` (~2 Mo) | **ATTENTION (512 MiB max gratuit)** | Les offres gratuites PythonAnywhere limitent le disque à **512 MiB**. L'installation d'un virtualenv complet (`Django` + `pandas` + `scikit-learn` + `scipy` + `numpy`) peut consommer une part importante de ce quota (`pip install --no-cache-dir` recommandé). |

---

## 4. Analyse de sécurité (`TASK 1`, `TASK 2`, `TASK 3`)

L'audit confirme la cohérence complète des paramètres mis en place dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L19-L88) et documentés dans [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example#L1-L13) :

- **`DEBUG` :** `False` obligatoire via `DJANGO_DEBUG=False` en production.
- **`SECRET_KEY` :** en `DEBUG=False`, [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L61-L67) lève `ImproperlyConfigured` si `DJANGO_SECRET_KEY` est absente ou commence par `'django-insecure-'`, sans jamais afficher la clé.
- **`ALLOWED_HOSTS` :** paramétrable via `DJANGO_ALLOWED_HOSTS=<user>.pythonanywhere.com` (défaut local `127.0.0.1,localhost`).
- **`CSRF_TRUSTED_ORIGINS` :** paramétrable via `DJANGO_CSRF_TRUSTED_ORIGINS=https://<user>.pythonanywhere.com`.
- **HTTPS & Proxy TLS :** pilotés par `DJANGO_HTTPS_ENABLED=True` (indépendant de `DEBUG`, préservant ainsi `manage.py test`), activant `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True` et `SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https')` (indispensable derrière le reverse proxy HTTPS PythonAnywhere pour éviter les boucles de redirection).
- **Cookies & Dashboard :** `SESSION_COOKIE_HTTPONLY=True`, `CSRF_COOKIE_HTTPONLY=False` (préservé pour que [dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js#L22-L44) lise `csrftoken` et envoie `X-CSRFToken`).
- **HSTS (`SECURE_HSTS_SECONDS`) :** maintenu à `0` par défaut (avertissement unique attendu `security.W004` lors de `check --deploy`), à n'augmenter qu'après validation complète du domaine HTTPS.
- **Protection `.env` & secrets :** `.env` est exclu par [`.gitignore`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.gitignore) et devra être créé manuellement sur PythonAnywhere (jamais dans Git).
- **Point de vigilance sécurité API :** l'endpoint d'ingestion `POST /post/` reste en `AllowAny` sans jeton d'authentification capteur (conforme au cahier des charges actuel, mais exposé publiquement dès mise en ligne sur Internet).

---

## 5. Analyse de la base de données (SQLite)

- **Configuration actuelle :** `DATABASES['default']['NAME'] = BASE_DIR / 'db.sqlite3'` ([projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L100-L105)) produit automatiquement un chemin absolu Linux valide (`/home/<user>/<projet>/db.sqlite3`).
- **Migrations :** `4` migrations (`0001` à `0004`) synchronisées et reproductibles sur une base vierge serveur via `python manage.py migrate`.
- **Persistance & Git :** `db.sqlite3` est ignorée dans [`.gitignore`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.gitignore), évitant tout écrasement lors des `git pull` de mise à jour.
- **Limites sur PythonAnywhere :**
  - **Concurrence d'écriture :** PythonAnywhere avertit explicitement du risque d'erreur `sqlite3.OperationalError: database is locked` si l'application web WSGI et une tâche planifiée / *Always-On* écrivent simultanément sur le même fichier SQLite (pour un seul capteur toutes les `20 min`, la charge est faible, mais les accès simultanés web + tâche d'escalade doivent rester courts — ce que font déjà nos `transaction.atomic()`).
  - **Sauvegardes :** aucune sauvegarde applicative automatique de `db.sqlite3` n'est intégrée dans le dépôt ; des exports/sauvegardes manuels ou planifiés sur le serveur sont nécessaires avant chaque mise à jour.

---

## 6. Analyse des fichiers statiques et interface

- **Paramètres :** `STATIC_URL = '/static/'` et `STATIC_ROOT = BASE_DIR / 'staticfiles'` ([projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L177-L178)) ; `staticfiles/` est bien ignoré dans [`.gitignore`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.gitignore#L8).
- **Assets locaux :** [dashboard.css](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/css/dashboard.css), [dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js) et les statiques de Django Admin sont prêts pour `python manage.py collectstatic`.
- **Configuration requise côté PythonAnywhere (*Web tab → Static files*) :**
  - URL : `/static/`
  - Directory : `/home/<user>/<projet>/staticfiles`
- **ECharts & Templates :** [dashboard.html](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/templates/DHT/dashboard.html#L8) charge ECharts `5.5.1` via CDN (`cdn.jsdelivr.net`), exécuté côté navigateur client (indépendant des restrictions sortantes PythonAnywhere, mais dépendant de la connexion Internet de l'utilisateur ; un `/favicon.ico` est absent et génère un `404` mineur).

---

## 7. Analyse des services externes et fonctionnalités

| Service / Fonctionnalité | Statut sur PythonAnywhere | Explication technique (code + documentation PythonAnywhere) |
| --- | --- | --- |
| **Gmail SMTP (`MAILERS`)** | **Partiellement compatible / Non testable hors serveur** | PythonAnywhere accorde une **exception officielle pour `smtp.gmail.com`** même sur offre gratuite (avec mot de passe d'application), contrairement aux autres serveurs SMTP bloqués. Toutefois, **l'envoi Gmail réel n'a pas encore été testé sans mock**. |
| **Telegram Bot API** | **Compatible avec réserve sur offre gratuite** | `api.telegram.org` figure sur l'allowlist officielle PythonAnywhere et l'envoi réel local a réussi (`message_id=11`). Sur offre gratuite, PythonAnywhere signale toutefois des risques de limitation/latence (`503`) via son proxy sortant ; de plus, `.env` devra contenir `3` Chat ID distincts en production. |
| **Commande `check_incident_escalations`** | **Code compatible, planification limitée** | La commande Django fonctionne en ligne de commande dans une console Bash/tâche PythonAnywhere, mais **la tâche Windows `ColdChain_Incident_Escalations` est propre à Windows** (et actuellement `Disabled`). |
| **Planification PythonAnywhere** | **Incompatible en offre gratuite à la minute** | PythonAnywhere offre gratuite : **1 seule tâche planifiée par jour** (ne respecte pas `1 h` / `2 h`). Offre payante : tâches **horaires** (1 fois/heure) ou **Always-On task** (boucle continue). Pour un délai de `1 h` / `2 h` précis sans nouvelle mesure, une *Always-On task* (offre payante) est nécessaire. |
| **MQTT & Mosquitto** | **Incompatible en hébergement PythonAnywhere** | PythonAnywhere **bloque tout port TCP entrant** autre que HTTP/HTTPS (`1883` impossible). On ne peut ni y héberger Mosquitto, ni utiliser `1883` sortant sur offre gratuite. MQTT reste donc un prototype local, distinct du déploiement WSGI. |
| **ESP8266 (`POST /post/`)** | **Compatible via HTTPS direct (non testé, matériel absent)** | En production PythonAnywhere, l'ESP8266 devra cibler directement `https://<user>.pythonanywhere.com/post/` (sans compter sur une redirection HTTP `301` qui casserait un `POST`) ; matériel non encore disponible/testé. |
| **Modèle IA C1 (`.joblib`)** | **Partiellement compatible (à vérifier sous Python 3.13)** | Chargement paresseux avec cache thread-safe et repli sûr à `None` en cas d'erreur ([DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py)). À tester sur la version Python/Scikit-learn du serveur, plus la question de gigue horodatage ESP8266. |

---

## 8. Limitations et risques (hébergement vs code applicatif)

### Limitations inhérentes à PythonAnywhere
- Pas de Python `3.14` en image système standard (`3.13` max supportée).
- Compte gratuit : `512 MiB` de disque, **1 tâche/jour** maximum, accès sortant filtré par *allowlist* / proxy, aucun port TCP entrant non-HTTP (pas de broker Mosquitto).
- Concurrence d'écriture SQLite limitée si tâche *Always-On* + requêtes web simultanées.

### Risques / points ouverts côté projet
- Compatibilité `requirements.txt` (`Django==6.1.3`, `pandas==3.1.2`, `scikit-learn==1.10.0`) et du binaire `.joblib` avec Python `3.13` non encore vérifiée.
- Envoi SMTP Gmail réel non encore testé (toujours mocké à ce jour).
- Chat ID Telegram unique (`9117309334`) utilisé pour les `3` rôles en `.env` local, et fallbacks `EMAIL_*` absents de `.env`.
- Endpoint `POST /post/` public sans jeton capteur, et dépôt Git local contenant des modifications non commitées + répertoires `.tmp_*`.

---

## 9. Tableau récapitulatif de conformité PythonAnywhere

| Domaine / Exigence | Statut | Justification synthétique |
| --- | --- | --- |
| Configuration sécurité Django (`TASK 1`–`3`) | **CONFORME** | `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DJANGO_HTTPS_ENABLED`, `SECURE_PROXY_SSL_HEADER`, cookies, `STATIC_ROOT` prêts et validés (`75/75`, `check --deploy` avec seul `W004` attendu). |
| Structure projet (`manage.py`, `wsgi.py`, `.gitignore`, `.env.example`) | **CONFORME** | Standard WSGI, `load_dotenv()`, `db.sqlite3` / `.env` / `staticfiles/` ignorés dans `.gitignore`. |
| Fichiers statiques (`collectstatic`, CSS/JS, ECharts CDN, Admin) | **CONFORME** *(mapping serveur à configurer)* | `STATIC_URL='/static/'`, `STATIC_ROOT` défini ; reste `collectstatic` + mapping `/static/` dans l'onglet *Web* lors du déploiement. |
| Version Python & dépendances ML (`Python 3.14` vs `3.13`, `512 MiB`, `.joblib`) | **NON CONFORME** *(en l'état `3.14`)* / **PARTIEL** | Local en `Python 3.14.0` (non supportée sur PythonAnywhere qui s'arrête à `3.13`) ; compatibilité *wheels* + `.joblib` et quota `512 MiB` à vérifier sur serveur. |
| Base de données SQLite & migrations | **PARTIEL** | Migrations `0001`–`0004` propres et chemin `Path` compatible Linux ; vigilance sur verrous SQLite si tâche *Always-On* + absence de backup auto. |
| Gmail SMTP (avec mot de passe d'application) | **NON TESTABLE** *(localement sans envoi réel)* / **PARTIEL** | Exception Gmail autorisée sur PythonAnywhere, mais **jamais testé en réel sans mock** ni sur PythonAnywhere. |
| Telegram Bot API (`9117309334`) | **PARTIEL** | `api.telegram.org` dans l'allowlist et envoi local vérifié ; réserve de stabilité proxy en offre gratuite + `3` Chat ID réels distincts à configurer. |
| Automatisation escalades (`check_incident_escalations`) | **PARTIEL** *(selon offre)* | Compatible en CLI, **non conforme en offre gratuite** (1 tâche/jour max, ne respecte pas `+1 h` / `+2 h`) ; nécessite offre payante (*Always-On task* / boucle `60 s`). |
| Prototype MQTT / Mosquitto | **NON CONFORME** *(sur PythonAnywhere)* | Ports TCP entrants bloqués sur PythonAnywhere (HTTP/HTTPS uniquement) ; reste un prototype local distinct. |
| ESP8266 HTTPS (`POST /post/`) | **NON TESTABLE** *(matériel absent)* | Backend REST prêt (attention à l'URL `https://.../post/` directe et à l'absence de jeton capteur), mais aucun matériel ni firmware testé. |

---

## 10. Liste des corrections nécessaires avant déploiement

1. **Vérifier / aligner la version Python et les dépendances pour Python `3.13` :** valider l'installation de `requirements.txt` dans un environnement Python `3.13` (et le chargement de `rf_temp_15m_c1.joblib`, ou prévoir le réentraînement `ml_train_c1.py` côté serveur).
2. **Tester un envoi Gmail SMTP réel** (hors mock, sur copie isolée) avant de déployer.
3. **Finaliser le `.env` cible de production** (hors Git) : vraie `DJANGO_SECRET_KEY` aléatoire `>= 50` caractères, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_HTTPS_ENABLED=True`, `DJANGO_SECURE_HSTS_SECONDS=0`, `3` Chat ID Telegram réels et `3` emails de secours `EMAIL_*`.
4. **Nettoyer et figer le dépôt Git :** supprimer les dossiers temporaires locaux (`.tmp_*`), commiter proprement les modifications applicatives validées avant clonage/pull sur PythonAnywhere.
5. **Définir la stratégie d'offre PythonAnywhere** pour `check_incident_escalations` (offre payante + *Always-On task* si escalade automatique `+1 h`/`+2 h` requise en continu sans mesure entrante).

---

## 11. Ordre recommandé des prochaines étapes

1. **Validation locale finale :** exécuter un test réel Gmail SMTP contrôlé (sur copie isolée) et vérifier la compatibilité des dépendances avec Python `3.13`.
2. **Propreté Git :** nettoyer les dossiers `.tmp_*` lorsque les vérifications locales sont terminées et commiter les changements sources (sans `.env`, `db.sqlite3`, `staticfiles/`).
3. **Préparation sur PythonAnywhere (lors du déploiement) :**
   - Cloner le dépôt, créer le virtualenv Python `3.13` (`pip install --no-cache-dir -r requirements.txt`), vérifier `joblib` (`rf_temp_15m_c1.joblib`) ;
   - Créer `.env` production sur le serveur, exécuter `manage.py check --deploy`, `manage.py migrate`, `manage.py collectstatic`, `createsuperuser` + `ensure_role_groups()` + création `FRIGO-01` / `esp8266-001` ;
   - Configurer le fichier WSGI, le chemin Virtualenv, le mapping `/static/` → `staticfiles/`, et activer *Force HTTPS* ;
   - Tester `/`, `/admin/`, login, ACK, Gmail/Telegram réels, puis activer `DJANGO_SECURE_HSTS_SECONDS` seulement après validation complète ;
   - Configurer la tâche planifiée / *Always-On task* `check_incident_escalations`.
4. **Intégration matérielle ESP8266 / DHT11 (dès réception) :** développer le firmware pointant directement vers `https://<user>.pythonanywhere.com/post/` et valider le flux complet (y compris le comportement IA C1).
