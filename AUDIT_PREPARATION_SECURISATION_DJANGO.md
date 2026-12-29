# AUDIT_PREPARATION_SECURISATION_DJANGO — Audit technique de préparation à la sécurisation production (HTTPS / PythonAnywhere)

Audit strictement en lecture seule analysant la configuration Django actuelle de **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`) en vue d'une sécurisation compatible à la fois avec **le développement local (`localhost:8000` / tests)** et un **futur déploiement HTTPS sur PythonAnywhere**.

> **Contraintes respectées :** audit en lecture seule, aucun fichier existant modifié, `.env` et [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) inchangées, aucune dépendance installée, aucune migration ni déploiement lancés, tâche planifiée Windows intacte, aucun secret affiché, aucun commit/push.

---

## 1. État actuel vérifié

### Fichiers inspectés
- **[projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py)** :
  - `load_dotenv(BASE_DIR / ".env")` charge `.env` au démarrage ([L17-L18](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L17-L18)).
  - `SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY') or 'django-insecure-dev-key-change-in-production'` ([L26](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L26)).
  - `DEBUG = True` codé en dur ([L29](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L29)).
  - `ALLOWED_HOSTS = ['*']` codé en dur ([L31](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L31)).
  - Aucune directive HTTPS / sécurité définie explicitement (`CSRF_TRUSTED_ORIGINS = []`, `SESSION_COOKIE_SECURE = False`, `CSRF_COOKIE_SECURE = False`, `SECURE_SSL_REDIRECT = False`, `SECURE_PROXY_SSL_HEADER = None`, `SECURE_HSTS_SECONDS = 0`).
  - `DATABASES['default']` : SQLite sur `BASE_DIR / 'db.sqlite3'` ([L78-L83](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L78-L83)).
  - `STATIC_URL = 'static/'` ([L122](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L122)) ; `STATIC_ROOT = None`, `STATICFILES_DIRS = []` (les assets vivent dans `DHT/static/DHT/`).
  - Email Gmail (`MAILERS['default']`, `smtp.gmail.com:587`, `use_tls=True`, `DEFAULT_FROM_EMAIL`) et Telegram (`TELEGRAM_TOKEN`, `TELEGRAM_{TECHNICIAN,MANAGER,CEO}_CHAT_ID`) lus depuis `.env` ([L129-L150](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L129-L150)).
- **[projet/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/urls.py)** : expose `admin/` et inclut `DHT.urls` (`/` dashboard avec `@ensure_csrf_cookie`, `/post/`, `/list/`, `/api/*`).
- **[projet/wsgi.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/wsgi.py)** : standard (`os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'projet.settings')`, `application = get_wsgi_application()`).
- **[`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example)** : `17` clés documentées (contient `DJANGO_SECRET_KEY=`, mais **aucune** variable d'environnement dédiée au mode production : `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_HTTPS_ENABLED`, etc.). `.env` locale n'a pas encore `DJANGO_SECRET_KEY` renseignée.
- **[`.gitignore`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.gitignore)** : ignore `.env`, `.env.*`, `__pycache__/`, `*.py[cod]`, `.venv/`, `db.sqlite3`, mais **n'ignore pas encore `staticfiles/`** (ni les dossiers temporaires de test `.tmp_*`).
- **[requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt)** : `Django==6.1.3`, `djangorestframework==3.18.3`, `pyTelegramBotAPI==4.37.1`, `python-dotenv==1.2.4`, `pandas==3.1.2`, `scikit-learn==1.10.0`, `joblib==1.6.0`, `paho-mqtt==2.2.0`.
- **[DHT/views.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/views.py)** & **[DHT/static/DHT/js/dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js#L22-L44)** : le dashboard pose le cookie `csrftoken` via `@ensure_csrf_cookie`, puis `dashboard.js` lit `document.cookie` (`getCookie("csrftoken")`) pour envoyer l'en-tête `X-CSRFToken` sur les requêtes `POST`.

---

## 2. Problèmes identifiés

1. **`DEBUG = True` non paramétrable :** expose traces détaillées, variables locales et configuration en cas d'exception, et ne permet pas de basculer proprement entre local et production sans modifier le code.
2. **Clé secrète de secours faible :** si `DJANGO_SECRET_KEY` est omise dans `.env` en production, Django démarre avec la chaîne publique `'django-insecure-dev-key-change-in-production'`.
3. **`ALLOWED_HOSTS = ['*']` codé en dur :** désactive la validation de l'en-tête HTTP `Host`.
4. **Absence complète des paramètres HTTPS / Proxy / Cookies sécurisés :** `SECURE_PROXY_SSL_HEADER`, `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `CSRF_TRUSTED_ORIGINS` et `SECURE_HSTS_SECONDS` ne sont pas configurés.
5. **Absence de `STATIC_ROOT` pour `collectstatic` :** avec `DEBUG = False`, Django WSGI ne sert plus les fichiers statiques ; sans `STATIC_ROOT`, `collectstatic` échoue et le dashboard perd ses fichiers CSS/JS.
6. **Risque de régression sur `manage.py test` si les flags HTTPS sont liés à `not DEBUG` :** Django's `DiscoverRunner` force `DEBUG = False` pendant `manage.py test`. Lier `SECURE_SSL_REDIRECT = not DEBUG` ou `CSRF_COOKIE_SECURE = not DEBUG` ferait rediriger ou bloquer les appels HTTP simulés des `75` tests existants (`http://testserver`).
7. **Risque de blocage AJAX si `CSRF_COOKIE_HTTPONLY = True` :** `dashboard.js` lit `csrftoken` via `document.cookie` ; passer ce cookie en `HttpOnly` casserait la connexion, le ACK, les commentaires et l'archivage dans le dashboard.
8. **Configuration `.env` et `.gitignore` incomplète pour la production :** aucune clé de contrôle d'environnement (`DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_HTTPS_ENABLED`, etc.) dans `.env.example` et absence de `staticfiles/` dans `.gitignore`.

---

## 3. Tableau des paramètres actuels et recommandés

| Paramètre | Valeur actuelle | Recommandé (Dev local `localhost:8000`) | Recommandé (Prod HTTPS PythonAnywhere) |
| --- | --- | --- | --- |
| `DEBUG` | `True` (fixe) | `True` (via `DJANGO_DEBUG=True` par défaut en dev) | **`False`** (`DJANGO_DEBUG=False` obligatoire) |
| `SECRET_KEY` (`DJANGO_SECRET_KEY`) | Repli `'django-insecure-...'` même si `DEBUG=False` | Repli dev accepté uniquement si `DEBUG=True` | **Obligatoire via `.env`** (clé aléatoire longue `>= 50` car. ; refus de démarrer si absente/`django-insecure-` quand `DEBUG=False`) |
| `ALLOWED_HOSTS` | `['*']` | `['127.0.0.1', 'localhost']` *(+ IP LAN si test ESP8266 local)* | **`['<user>.pythonanywhere.com']`** (via `DJANGO_ALLOWED_HOSTS`, jamais `'*'`) |
| `CSRF_TRUSTED_ORIGINS` | `[]` | `['http://127.0.0.1:8000', 'http://localhost:8000']` *(ou vide par défaut)* | **`['https://<user>.pythonanywhere.com']`** (via `DJANGO_CSRF_TRUSTED_ORIGINS`) |
| `SESSION_COOKIE_SECURE` | `False` | `False` *(obligatoire sur `http://localhost:8000`)* | **`True`** *(via `DJANGO_HTTPS_ENABLED=True`)* |
| `CSRF_COOKIE_SECURE` | `False` | `False` *(obligatoire sur `http://localhost:8000`)* | **`True`** *(via `DJANGO_HTTPS_ENABLED=True`)* |
| `SESSION_COOKIE_HTTPONLY` | `True` (défaut Django) | `True` | `True` |
| `CSRF_COOKIE_HTTPONLY` | `False` (défaut Django) | **`False`** *(requis par `dashboard.js`)* | **`False`** *(requis par `dashboard.js`)* |
| `SECURE_PROXY_SSL_HEADER` | `None` | `None` | **`('HTTP_X_FORWARDED_PROTO', 'https')`** *(reverse proxy HTTPS PythonAnywhere)* |
| `SECURE_SSL_REDIRECT` | `False` | `False` | **`True`** *(via `DJANGO_HTTPS_ENABLED=True` ; ou « Force HTTPS » côté PythonAnywhere, en appelant directement `https://.../post/` depuis l'ESP8266)* |
| `SECURE_HSTS_SECONDS` | `0` | `0` | **`3600` puis `31536000`** *(progressif après validation HTTPS)* |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | `False` | `False` | `False` sur domaine partagé `*.pythonanywhere.com` *(ou `True` uniquement sur domaine propre)* |
| `SECURE_CONTENT_TYPE_NOSNIFF` | `True` (défaut Django 6.1) | `True` | `True` |
| `X_FRAME_OPTIONS` | `'DENY'` (défaut Django) | `'DENY'` | `'DENY'` |
| `STATIC_URL` | `'static/'` | `'/static/'` | `'/static/'` |
| `STATIC_ROOT` | `None` | `BASE_DIR / 'staticfiles'` *(inoffensif en dev)* | **`BASE_DIR / 'staticfiles'`** + `manage.py collectstatic` |
| `STATICFILES_DIRS` | `[]` | `[]` *(assets déjà dans `DHT/static/`)* | `[]` |
| `DATABASES` | `BASE_DIR / 'db.sqlite3'` | `BASE_DIR / 'db.sqlite3'` *(ou `DJANGO_DB_PATH` optionnel)* | SQLite sur disque persistant PythonAnywhere (hors dépôt Git) |
| Email / Telegram | Lu depuis `.env` | Idem `.env` local | Idem `.env` serveur avec Chat ID & emails finaux par rôle |

---

## 4. Risques pour la production

1. **Divulgation d'informations internes (`DEBUG=True`) :** toute erreur HTTP `500` ou `404` expose la configuration, la pile d'appels et les routes applicatives.
2. **Usurpation / empoisonnement d'en-tête `Host` (`ALLOWED_HOSTS=['*']`) :** permet d'accepter des requêtes forçant un faux nom d'hôte.
3. **Compromission de session / signatures (`SECRET_KEY` par défaut) :** la clé `'django-insecure-dev-key-change-in-production'` est publique dans le code source ; toute session signée avec elle serait falsifiable.
4. **Cookies transmis en clair et échecs CSRF en HTTPS :** sans `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, `SECURE_PROXY_SSL_HEADER` et `CSRF_TRUSTED_ORIGINS`, les cookies pourraient transiter hors HTTPS ou les requêtes `POST` authentifiées (`/admin/`, `/api/auth/login/`, `/api/incidents/*/ack|comment|archive/`) seraient rejetées par `CsrfViewMiddleware` en `403`.
5. **Interface web cassée sans `STATIC_ROOT` :** en `DEBUG=False`, `/static/DHT/css/dashboard.css`, `/static/DHT/js/dashboard.js` et les statiques de `/admin/` ne seront plus servis sans `STATIC_ROOT` + `collectstatic` + mapping PythonAnywhere.
6. **Absence de jeton capteur sur `POST /post/` :** `Dhtviews` utilise `AllowAny` (conforme au TP local initial), ce qui signifie qu'une fois exposé publiquement sur Internet, toute requête JSON valide sur `https://<domaine>/post/` avec un `device_uid` actif connu (`esp8266-001`) peut injecter une mesure. *(À évaluer si le cahier des charges autorise/souhaite une protection complémentaire sans casser la compatibilité attendue.)*

---

## 5. Plan de sécurisation étape par étape (pour la future phase d'implémentation)

1. **Paramétrer [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py) par variables d'environnement avec garde-fous :**
   - Ajouter des helpers sûrs (`_get_bool_env`, `_get_csv_env`, `_get_int_env`) ;
   - Pilotage séparé de `DEBUG` (`DJANGO_DEBUG`, défaut `True` en dev local) et des options HTTPS (`DJANGO_HTTPS_ENABLED`, défaut `False` en dev/test) ;
   - Exiger une vraie `DJANGO_SECRET_KEY` lorsque `DEBUG=False` et `DJANGO_HTTPS_ENABLED=True` (ou via contrôle de démarrage production / `manage.py check --deploy`) ;
   - Définir `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `STATIC_URL = '/static/'`, `STATIC_ROOT = BASE_DIR / 'staticfiles'`, `SECURE_PROXY_SSL_HEADER`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS` (conditionnés par `DJANGO_HTTPS_ENABLED`, tout en gardant `CSRF_COOKIE_HTTPONLY = False`).
2. **Mettre à jour [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example) et [`.gitignore`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.gitignore) :**
   - Documenter les variables de déploiement dans `.env.example` (`DJANGO_DEBUG=`, `DJANGO_ALLOWED_HOSTS=`, `DJANGO_CSRF_TRUSTED_ORIGINS=`, `DJANGO_HTTPS_ENABLED=`, `DJANGO_SECURE_HSTS_SECONDS=`) ;
   - Ajouter `staticfiles/` dans `.gitignore` (sans toucher aux secrets `.env`).
3. **Valider les deux profils sans régression :**
   - **Profil local :** vérifier `manage.py check`, `manage.py test` (`75/75`), `manage.py runserver 127.0.0.1:8000` (login, dashboard, ACK, CSV, statiques) ;
   - **Profil simulation production :** exécuter `DJANGO_DEBUG=False DJANGO_HTTPS_ENABLED=True DJANGO_SECRET_KEY=... DJANGO_ALLOWED_HOSTS=example.pythonanywhere.com DJANGO_CSRF_TRUSTED_ORIGINS=https://example.pythonanywhere.com python manage.py check --deploy` et `collectstatic --dry-run` / `collectstatic` local contrôlé.

---

## 6. Précautions pour préserver le fonctionnement local

- **Dissocier `DEBUG` et les drapeaux HTTPS (`DJANGO_HTTPS_ENABLED`) :**
  - Ne **jamais** écrire `SECURE_SSL_REDIRECT = not DEBUG` ni `CSRF_COOKIE_SECURE = not DEBUG`, car `manage.py test` force `DEBUG = False` et ferait échouer tous les tests HTTP simulés sur `http://testserver`.
  - Laisser `DJANGO_HTTPS_ENABLED=False` par défaut en local préserve instantanément `http://localhost:8000`, `http://127.0.0.1:8000` et les `75` tests sans rien casser.
- **Conserver `CSRF_COOKIE_HTTPONLY = False` :** indispensable pour que `dashboard.js` continue à lire le cookie `csrftoken` et à l'envoyer dans `X-CSRFToken` lors de la connexion, du ACK, des commentaires et de l'archivage.
- **Conserver `APPEND_SLASH = True` et la tolérance DRF sur `POST /post/` :** `POST /post/` reste utilisable par l'ESP8266 sans cookie de session ni CSRF.
- **Laisser la configuration MQTT, les notifications et `check_incident_escalations` inchangés :** aucun impact sur `DHT/services.py`, `DHT/notifications.py` ou le subscriber MQTT local.

---

## 7. Points spécifiques à PythonAnywhere

| Composant | Statut de préparation | Détails & actions nécessaires |
| --- | --- | --- |
| **WSGI** | **Compatible avec configuration serveur** | [projet/wsgi.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/wsgi.py) est standard ; côté PythonAnywhere, le fichier `/var/www/<user>_pythonanywhere_com_wsgi.py` devra ajouter le dossier projet à `sys.path`, définir `DJANGO_SETTINGS_MODULE='projet.settings'` et importer `get_wsgi_application()`. |
| **Variables d'environnement (`.env`)** | **Compatible (`.env` déjà lu par `settings.py`)** | `load_dotenv(BASE_DIR / '.env')` dans `projet/settings.py` charge automatiquement le `.env` déposé sur le serveur (car `.env` n'est pas suivi dans Git). |
| **Virtualenv & Dépendances** | **À vérifier sur l'hébergement** | `requirements.txt` contient `Django==6.1.3` et `scikit-learn==1.10.0`. **Important :** PythonAnywhere ne propose pas toujours Python `3.14` selon l'image système ; il faudra vérifier que la version Python du virtualenv PythonAnywhere est compatible avec `Django==6.1.3` et surtout que `rf_temp_15m_c1.joblib` se charge sans erreur avec la version exacte de `scikit-learn` / `numpy` installée sur le serveur (sinon réentraîner `ml_train_c1.py` directement dans l'environnement cible). |
| **Fichiers statiques** | **Nécessite une adaptation** | Ajouter `STATIC_ROOT = BASE_DIR / 'staticfiles'`, exécuter `python manage.py collectstatic` sur PythonAnywhere, et déclarer dans l'onglet *Web → Static files* le mapping URL `/static/` → `/home/<user>/<repo>/staticfiles`. |
| **Migrations & SQLite** | **Compatible avec précaution** | Exécuter `python manage.py migrate` sur PythonAnywhere et créer le superutilisateur/groupes/capteurs. Ne pas écraser la base serveur lors des mises à jour Git (`db.sqlite3` est dans `.gitignore`). |
| **HTTPS et domaine** | **Nécessite une adaptation** | Renseigner `DJANGO_ALLOWED_HOSTS=<user>.pythonanywhere.com`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://<user>.pythonanywhere.com`, `SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https')`, et appeler directement `https://.../post/` depuis l'ESP8266 (sans compter sur une redirection HTTP `301` pour un `POST`). |
| **Tâche planifiée `check_incident_escalations`** | **À vérifier / Limite d'hébergement** | Sous Linux PythonAnywhere, la tâche Windows n'existe pas. De plus, l'onglet *Tasks* standard PythonAnywhere ne lance pas un cron toutes les **1 minute** (fréquence journalière sur compte gratuit, horaire sur plan payant ; l'exécution à la minute nécessite une *Always-On task* payante). |
| **Sorties réseau Gmail SMTP / Telegram / MQTT** | **À vérifier sur l'hébergement** | Les comptes gratuits PythonAnywhere bloquent ou restreignent les connexions sortantes (`smtp.gmail.com:587` notamment) à une liste blanche HTTP ; vérifier les sorties SMTP Gmail et `api.telegram.org` selon le type de compte. En outre, l'architecture standard PythonAnywhere WSGI cible la voie **REST HTTPS** (pas le broker Mosquitto ni `run_mqtt_subscriber`). |
