# AUDIT_DASHBOARD — Préparation du Dashboard Cold Chain Monitoring

Audit réalisé sur le backend Django (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`) sans aucune modification du code applicatif, des migrations, de la configuration ni de la base `db.sqlite3`.

---

## 1. État actuel du backend

### 1.1 Modèles et données disponibles
Les migrations `0001` à `0004` sont appliquées et vérifiées (`python manage.py check` : `0 issues`). Les modèles disponibles dans [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py) sont :
- **`Refrigerator`** : `code`, `name`, `location`, `min_temp` (`2.0`), `max_temp` (`8.0`), `is_active`, `created_at`.
- **`Sensor`** : `refrigerator` (`PROTECT`), `device_uid`, `sensor_type`, `is_active`, `last_seen_at`, `created_at`.
- **`Measurement`** *(alias `Dht11`)* : `refrigerator` (`PROTECT`), `sensor` (`PROTECT`, nullable), `temperature`, `humidity`, `recorded_at` (index `(refrigerator, -recorded_at)`).
- **`Incident`** : `refrigerator` (`PROTECT`), `status` (`OPEN`, `CLOSED`, `ARCHIVED`), `severity` (`LOW_TEMP`, `HIGH_TEMP`), `escalation_level`, `is_acknowledged`, `opened_at`, `closed_at`, `closed_by`, `archived_at`, `archived_by`, `duration_seconds`, `trigger_temp`, `min_temp_observed`, `max_temp_observed`, `out_of_range_count`.
- **`Acknowledgment`** : `incident`, `user`, `role_at_ack`, `note`, `acknowledged_at`.
- **`Comment`** : `incident`, `user`, `content`, `created_at`.
- **`Notification`** : `incident`, `recipient_user`, `notification_type`, `escalation_level`, `recipient_role`, `channel`, `recipient_address`, `message`, `delivery_status`, `error_detail`, `attempted_at`, `completed_at`.

La base [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) contient déjà `FRIGO-01`, `esp8266-001` et `2` mesures historiques (`id=1` et `id=2`, datées du `2026-11-12`).

### 1.2 Vues, API, Templates et Tests
- **API existante ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py), [DHT/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/urls.py)) :** uniquement `GET /list/` et `POST /post/` (avec gestion automatique des incidents dans [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py) et notifications hiérarchiques dans [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py)).
- **Vues HTML & fichiers statiques :** [DHT/views.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/views.py) est vide ; aucun dossier `templates/` ni `static/` n'existe encore (`APP_DIRS=True` et `STATIC_URL='static/'` sont prêts dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py)).
- **Suite de tests :** `27/27` tests passent dans [DHT/tests.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py).

---

## 2. Tableau Fonctionnalité / Données disponibles / Éléments manquants

| Fonctionnalité attendue | Données disponibles en base | Éléments manquants |
| --- | --- | --- |
| **1. Température et humidité actuelles** | `Measurement` (`temperature`, `humidity`, `recorded_at`), `Sensor.last_seen_at`, `Refrigerator` (`min_temp`, `max_temp`) | Endpoint de synthèse retournant la dernière mesure par réfrigérateur ; cartes KPI HTML/JS. |
| **2. Graphiques historiques (Apache ECharts)** | `Measurement` indexée par `(refrigerator, -recorded_at)` ; seuils `min_temp` / `max_temp` pour bande `2–8 °C` | Endpoint séries temporelles filtrable ; intégration frontend Apache ECharts (température, humidité, seuils). |
| **3. Historique des mesures** | `Measurement` + `GET /list/` existant | Endpoint paginé/filtrable trié du plus récent au plus ancien ; tableau HTML/JS sans modifier `GET /list/`. |
| **4. Prédiction IA à 15 minutes (Random Forest)** | Historique `Measurement` (`temperature`, `humidity`, `recorded_at`) | Module Random Forest (`scikit-learn` absent de `requirements.txt`), endpoint de prédiction et affichage prévu dans l'UI (zone dédiée prête à accueillir la courbe/valeur `+15 min`). |
| **5. Incident actif, durée et min/max** | `Incident` (`status`, `severity`, `opened_at`, `closed_at`, `duration_seconds`, `min_temp_observed`, `max_temp_observed`, `out_of_range_count`, `escalation_level`) | Calcul dynamique de la durée pour un incident `OPEN` (`now - opened_at`) ; serializers/endpoints incidents (actif, fermés, archivage). |
| **6. ACK et commentaires des opérateurs** | `Acknowledgment` (`user`, `role_at_ack`, `note`, `acknowledged_at`), `Comment` (`user`, `content`, `created_at`), groupes `TECHNICIAN`/`MANAGER`/`CEO` | Authentification session Django pour tracer `user` ; endpoints `POST` d'acquittement (sans fermer l'incident) et de commentaire ; interface opérateur. |
| **7. Sélection de période et zoom des graphiques** | `Measurement.recorded_at` (`DateTimeField` indexé, UTC) | Paramètres de filtre temporel (`range` / `start` / `end`) côté API ; sélecteur de période HTML et `dataZoom` Apache ECharts. |
| **8. Export CSV et PNG** | Données `Measurement` / `Incident` en base | Endpoint backend CSV (`csv` stdlib Python, UTF-8 BOM) ; bouton d'export PNG via Apache ECharts (`getDataURL` / `saveAsImage`). |

---

## 3. Endpoints existants et endpoints à prévoir

### 3.1 Endpoints existants (à conserver intacts)
- `GET /list/` : contrat historique `{"data": [{"id", "temperature", "humidity", "date"}]}`.
- `POST /post/` : ingestion capteur (`temperature`, `humidity`, `device_uid` optionnel) + incident + alertes.
- `GET /admin/` : administration Django.

### 3.2 Endpoints et routes à prévoir pour le dashboard

**Routes Web (HTML — `DHT/views.py`) :**
- `GET /` *(ou `/dashboard/`)* : page principale du dashboard Cold Chain.
- `GET /accounts/login/` et `POST /accounts/logout/` : authentification standard Django (nécessaire pour tracer `Acknowledgment.user`, `Comment.user` et `Incident.archived_by`).

**API REST JSON (sous `/api/` pour isoler des routes historiques) :**
- `GET /api/dashboard/` : état courant des réfrigérateurs, dernière mesure disponible, statut (`NORMAL` / `ALERT`), incident `OPEN` actif (durée en cours, `min_temp_observed`, `max_temp_observed`, `is_acknowledged`), et emplacement prévu pour `prediction_15m` (`null` tant que le module ML n'est pas implémenté).
- `GET /api/measurements/` : historique et séries temporelles filtrables (`?refrigerator=FRIGO-01&range=24h|7d|30d|all&start=...&end=...&limit=...`).
- `GET /api/measurements/export/csv/` : export CSV des mesures selon les mêmes filtres de réfrigérateur et de période.
- `GET /api/incidents/` : liste des incidents (`?status=OPEN|CLOSED|ARCHIVED&refrigerator=...`) avec ACK, commentaires et notifications associées.
- `POST /api/incidents/<int:pk>/ack/` *(authentifié)* : crée un `Acknowledgment` (avec `role_at_ack` déduit du groupe de l'utilisateur et `note` facultative) et passe `Incident.is_acknowledged = True` sans modifier `status`.
- `POST /api/incidents/<int:pk>/comment/` *(authentifié)* : ajoute un `Comment` horodaté sur l'incident.
- `POST /api/incidents/<int:pk>/archive/` *(authentifié)* : passe un incident `CLOSED` à `ARCHIVED` (`archived_at`, `archived_by`) dans le respect de `check_incident_lifecycle_consistency`.

---

## 4. Architecture proposée et points techniques

### 4.1 Architecture simple (HTML / CSS / JS + ECharts + DRF)
- **Templates Django :** `DHT/templates/DHT/dashboard.html` (et `registration/login.html` minimal si besoin).
- **Statiques :** `DHT/static/DHT/css/dashboard.css` et `DHT/static/DHT/js/dashboard.js` + intégration d'Apache ECharts (fichier statique local ou CDN selon besoin réseau du TP).
- **Backend :** séparation claire entre `DHT/views.py` (rendu HTML) et `DHT/api.py` + `DHT/serializers.py` (API JSON DRF + export CSV).
- **Aucune technologie superflue :** pas de framework SPA (React/Vue), pas de WebSocket/Redis ; actualisation périodique simple via `fetch()` JavaScript (ex. toutes les 10–15 s) et protection CSRF native de Django sur les `POST`.

### 4.2 Affichage des données historiques sans altérer l'existant
- Toutes les vues et endpoints du dashboard seront strictement en **lecture seule** sur `Measurement` (`GET`), et les `2` mesures historiques du `2026-11-12` resteront intactes.
- **Point d'attention critique :** comme ces `2` mesures datent du `12/11/2026`, un filtre par défaut strict sur « dernières 24 h » renverrait un graphique vide au démarrage. Il faudra :
  1. Toujours afficher la **dernière mesure existante** dans la carte KPI (quel que soit son âge) avec son horodatage exact.
  2. Proposer un sélecteur de période incluant `1h`, `24h`, `7j`, `30j` et `Tout l'historique` (`all`), avec repli clair ou période initiale adaptée pour voir immédiatement les mesures historiques.

### 4.3 Difficultés techniques identifiées
1. **Traçabilité utilisateur (`Acknowledgment.user`, `Comment.user`, `archived_by`) :** ces champs étant obligatoires (`PROTECT`), les boutons ACK / Commentaire / Archiver devront nécessiter une session authentifiée (`IsAuthenticated`), avec affichage clair de l'utilisateur connecté dans l'en-tête du dashboard.
2. **Cohérence de `duration_seconds` et `archived_at` :** pour un incident `OPEN`, la durée affichée est calculée à la volée (`now - opened_at`) sans écrire en base ; l'archivage n'est autorisé que sur un incident `CLOSED` (la `CheckConstraint` interdit d'archiver directement un incident `OPEN`).
3. **Fuseau horaire (`UTC` en base) :** convertir les timestamps ISO 8601 côté JavaScript dans le fuseau local du navigateur pour des axes ECharts lisibles.
4. **Export CSV Windows/Excel :** utiliser `csv.writer` (stdlib Python) avec encodage `utf-8-sig` et protection basique contre l'interprétation de formules Excel (`=`, `+`, `-`, `@` en début de chaîne texte si nécessaire).

---

## 5. Plan de développement proposé (découpé en petites tâches)

1. **TASK 06.2 — Endpoints API de lecture et export CSV :**
   - Serializers (`Refrigerator`, `Measurement`, `Incident`, `Acknowledgment`, `Comment`).
   - Endpoints `GET /api/dashboard/`, `GET /api/measurements/`, `GET /api/measurements/export/csv/`, `GET /api/incidents/`.
   - Tests unitaires sans modification des données existantes.
2. **TASK 06.3 — Endpoints d'actions opérateurs et authentification :**
   - Authentification session Django (login/logout) + permissions.
   - Endpoints `POST /api/incidents/<id>/ack/`, `comment/`, `archive/`.
   - Tests (ACK sans fermeture, commentaires multiples, archivage `CLOSED → ARCHIVED`, refus d'archiver `OPEN`, refus si non authentifié).
3. **TASK 06.4 — Frontend Dashboard HTML / CSS / JS + Apache ECharts :**
   - Template `dashboard.html`, CSS responsive simple, JS `fetch()`.
   - Cartes KPI (température/humidité actuelles, statut, incident actif + min/max + durée), sélecteur de période (`1h`/`24h`/`7j`/`30j`/`all`), graphique ECharts avec bande `2–8 °C`, `dataZoom`, export PNG (`saveAsImage`/`getDataURL`) et export CSV, panneau incidents/ACK/commentaires/archives, et emplacement dédié à la future prédiction 15 min.
4. **TASK 06.5 — Validation intégrée :**
   - Vérification complète du dashboard et de la non-régression de `GET /list/`, `POST /post/`, des alertes et de `db.sqlite3`.
