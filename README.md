# Cold Chain Monitoring — Surveillance Chaîne du Froid (2–8 °C)

Application web de surveillance thermique médicale (**2 à 8 °C**) construite avec **Django**, **Django REST Framework**, **SQLite**, **Apache ECharts**, **Machine Learning (`RandomForestRegressor` C1)** et notifications **Gmail + Telegram**.

---

## Architecture du projet

- **Backend Django (`projet/`, `DHT/`) :**
  - Authentification par session sur toutes les pages privées (`/`, `/dashboard/`, `/archivage/`) et API privées (`/api/dashboard/`, `/api/measurements/`, `/api/incidents/`).
  - Trois rôles métier via groupes Django : `TECHNICIAN`, `MANAGER`, `CEO` (+ `OperatorProfile` pour `telegram_chat_id`).
  - Modèles : `Refrigerator`, `Sensor`, `Measurement` (`source` `REAL` / `SIMULATION`), `Incident` (un incident `OPEN` par réfrigérateur et par `source`, gravité temporelle `>= 5 h` / `Moins de 5 h`), `Acknowledgment` (`1` par rôle et par incident), `Comment`, `Notification` et singleton `Reglages`.
  - API capteur dédiée `POST /api/releves/` protégée par en-tête `X-API-Key` avec validation physique (`-50..100 °C`, `0..100 %`) et retour de la période (`periode: 1200` s). Anciens endpoints `/post/` et `/list/` conservés.
  - Escalade des alertes par nombre de relevés hors plage (`1–3` Technicien, `4–6` Technicien + Manager, `>= 7` Technicien + Manager + CEO), à chaque relevé hors plage même après ACK, avec mode simulation (`Simulation`/`Simulé`) et option administrateur one-shot (`alertes_reelles`).
- **Frontend (`DHT/templates/DHT/`, `DHT/static/DHT/`) :**
  - Pages **Suivi** et **Archivage**, thème **clair / sombre**, badges `Simulation` / `Relevé reçu` / `Capteur hors ligne`, mini-courbe et temps écoulé, prévision IA (+15 min), ECharts (`1 h`, `6 h`, `24 h`, `7 j`, `Tout`, zoom, sélection de zone, stats de zone visible, export CSV et PNG), détail et journal des alertes.
- **Capteur ESP8266 / ESP32 :** sketch Arduino fourni dans `arduino/coldchain_esp8266_dht11/coldchain_esp8266_dht11.ino`.

---

## Installation (Windows / Linux)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Renseigner les variables nécessaires dans `.env` (sans jamais commiter `.env`) :
- `DJANGO_SECRET_KEY`, `SENSOR_API_KEY`, `SITE_BASE_URL`
- `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (mot de passe d'application Gmail)
- `TELEGRAM_TOKEN`, `TELEGRAM_TECHNICIAN_CHAT_ID`, `TELEGRAM_MANAGER_CHAT_ID`, `TELEGRAM_CEO_CHAT_ID`
- `DEMO_TECH_*`, `DEMO_MANAGER_*`, `DEMO_CEO_*` (mots de passe de démonstration lus uniquement depuis `.env`)

Appliquer les migrations puis lancer le serveur local :

```powershell
python manage.py migrate
python manage.py runserver
```

---

## Comptes et démonstration

1. Créer les 3 comptes de démonstration (mots de passe lus depuis `.env`) :
   ```powershell
   python manage.py create_demo_accounts
   ```
2. Préparer automatiquement comptes, réglages (`2–8 °C`, `1200 s`, `mode_simulation=True`) et cycle simulé complet de `15` relevés :
   ```powershell
   python manage.py prepare_demo
   ```

---

## Intelligence artificielle (+15 min, modèle C1)

- Artefact conservé : `DHT/ml/rf_temp_15m_c1.joblib` (inférence en mémoire via `DHT/ml_service.py`, échelle adaptée en simulation `20 s = 20 min`).
- Commande d'entraînement séparée (hors exécution web) :
  ```powershell
  python manage.py train_ia_c1 --csv chemin\vers\dataset.csv
  ```

---

## Déploiement HTTPS sur PythonAnywhere

1. Utiliser un environnement virtuel **Python 3.13** (`pip install --no-cache-dir -r requirements.txt`).
2. Configurer le fichier `.env` sur le serveur :
   ```env
   DJANGO_DEBUG=False
   DJANGO_SECRET_KEY=<cle_aleatoire_>=50_caracteres>
   DJANGO_ALLOWED_HOSTS=<utilisateur>.pythonanywhere.com
   DJANGO_CSRF_TRUSTED_ORIGINS=https://<utilisateur>.pythonanywhere.com
   DJANGO_HTTPS_ENABLED=True
   DJANGO_SECURE_HSTS_SECONDS=0
   ```
3. Exécuter sur le serveur :
   ```bash
   python manage.py check --deploy
   python manage.py migrate
   python manage.py collectstatic
   ```
4. Dans l'onglet **Web** PythonAnywhere :
   - pointer le fichier WSGI vers `projet.wsgi` en chargeant `.env` via `dotenv.load_dotenv(...)` ;
   - configurer le mapping statique `/static/` → `/home/<utilisateur>/<projet>/staticfiles` ;
   - activer **Force HTTPS**.

---

## Vérifications et tests automatisés

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```
