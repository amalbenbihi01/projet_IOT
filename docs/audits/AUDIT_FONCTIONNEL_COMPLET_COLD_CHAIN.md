# AUDIT_FONCTIONNEL_COMPLET_COLD_CHAIN — Audit technique et fonctionnel (Phase 1)

**Projet :** Cold Chain Monitoring
**Dossier local :** `C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`
**Dépôt GitHub :** `https://github.com/amalbenbihi01/projet_IOT` (`main` @ `8d90e7b`)
**Mode :** Audit strictement en lecture seule (aucune modification applicative, aucune migration, aucun test destructif, `.env` et `db.sqlite3` intacts, tâche Windows `ColdChain_Incident_Escalations` maintenue `Disabled`).

---

## 1. Architecture réellement trouvée

L'application actuelle repose sur une architecture **Django 6.1.3 + Django REST Framework 3.18.3** orientée **multi-réfrigérateurs / multi-capteurs** avec base **SQLite** (`db.sqlite3`), interface web **mono-page** (`dashboard.html`) utilisant **Apache ECharts 5.5.1**, module d'inférence **IA C1** (`RandomForestRegressor` via `scikit-learn`/`joblib`), module de notifications **Gmail SMTP (`MAILERS`) + Telegram (`pyTelegramBotAPI`)**, et un prototype local de **subscriber MQTT (`paho-mqtt`)**.

### Flux de données et traitements actuellement implémentés

1. **Ingestion des mesures :**
   - `POST /post/` (`Dhtviews` dans [DHT/api.py](../../DHT/api.py)) et le subscriber MQTT ([DHT/mqtt_subscriber.py](../../DHT/mqtt_subscriber.py)) convergent vers la fonction unique `ingest_measurement()` dans [DHT/services.py](../../DHT/services.py).
   - `GET /list/` (`Dlist`) reste conservé pour compatibilité historique.
2. **Gestion des incidents :**
   - `process_measurement_incident_with_status()` ([DHT/services.py](../../DHT/services.py)) crée un incident `OPEN` si `temperature < min_temp` (`LOW_TEMP`) ou `> max_temp` (`HIGH_TEMP`), met à jour `min_temp_observed` / `max_temp_observed` / `out_of_range_count` tant que l'incident reste `OPEN`, et le clôture (`CLOSED`) avec calcul de `duration_seconds` dès le retour dans `[min_temp, max_temp]`.
3. **Escalade et notifications (point de divergence majeur avec le cahier des charges cible) :**
   - `process_incident_escalations()` ([DHT/notifications.py](../../DHT/notifications.py)) fonctionne **par temps écoulé** (`0 s` → `TECHNICIAN`, `3600 s` → `MANAGER`, `7200 s` → `CEO`), **1 seul envoi réussi par niveau/canal/destinataire**, et non par paliers de relevés hors plage (`1–3`, `4–6`, `>=7`) avec envoi à chaque relevé.
   - `send_resolution_notifications()` envoie une notification `Retour à la normale` lors du passage à `CLOSED`.
4. **Frontend et API REST :**
   - Une seule page HTML ([dashboard.html](../../DHT/templates/DHT/dashboard.html)) pilotée par [dashboard.js](../../DHT/static/DHT/js/dashboard.js) consomme `/api/auth/*`, `/api/dashboard/`, `/api/measurements/`, `/api/measurements/export/csv/`, `/api/incidents/` et `/api/incidents/<pk>/{ack,comment,archive}/`.
5. **IA prédictive (+15 minutes) :**
   - [DHT/ml_service.py](../../DHT/ml_service.py) charge et met en cache [rf_temp_15m_c1.joblib](../../DHT/ml/rf_temp_15m_c1.joblib), extrait `9` variables causales ([DHT/ml_features_c1.py](../../DHT/ml_features_c1.py)) sur les `2` dernières mesures si `dt_minutes ∈ {1, 5, 10, 20}`, sinon retourne `None`.

### État vérifié de la base `db.sqlite3` (lecture seule)

- `Refrigerator` : `1` ligne (`FRIGO-01`, `2.0 °C` à `8.0 °C`, actif).
- `Sensor` : `1` ligne (`esp8266-001`, `DHT11`, actif).
- `Measurement` : `2` mesures historiques.
- `Incident` / `Notification` : `0` ligne.
- `Group` : `4` groupes (`TECHNICIAN`, `MANAGER`, `CEO`, `dev`).
- `User` : `4` utilisateurs actifs (`1` superutilisateur + `3` opérateurs rattachés aux groupes `TECHNICIAN`, `MANAGER`, `CEO`).

---

## 2. Arborescence utile du projet

```text
Projet_Labo_Temp/
├── manage.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── db.sqlite3
├── projet/
│   ├── settings.py                 # Config dev/prod HTTPS, MAILERS Gmail, Telegram, IA C1, MQTT
│   ├── urls.py                     # /admin/ + include("DHT.urls")
│   └── wsgi.py / asgi.py
└── DHT/
    ├── models.py                   # Refrigerator, Sensor, Measurement (+ alias Dht11), Incident, Acknowledgment, Comment, Notification
    ├── serializers.py              # Serializers historiques, dashboard, ACK, commentaires, archivage
    ├── api.py                      # /list/, /post/, /api/auth/*, /api/dashboard/, /api/measurements/*, /api/incidents/*
    ├── views.py                    # dashboard_view (avec @ensure_csrf_cookie, sans @login_required)
    ├── urls.py                     # 12 routes applicatives
    ├── services.py                 # ingest_measurement(), process_measurement_incident_with_status(), parser MQTT
    ├── notifications.py            # ESCALATION_RULES temporelles, get_email/telegram_recipients, _deliver_notification
    ├── admin.py                    # 7 modèles enregistrés (5 journaux en lecture seule)
    ├── ml_service.py               # Inférence C1 en mémoire + cache thread-safe
    ├── ml_features_c1.py           # 9 features multi-fréquences C1
    ├── ml_train_c1.py              # Script d'entraînement C1 (hors manage.py)
    ├── ml_features.py / ml_train.py# Ancien prototype V1 conservé
    ├── mqtt_subscriber.py          # Client paho-mqtt v2
    ├── management/commands/
    │   ├── check_incident_escalations.py
    │   └── run_mqtt_subscriber.py
    ├── migrations/
    │   ├── 0001_initial.py
    │   ├── 0002_refrigerator_sensor_rename_dht11_to_measurement.py
    │   ├── 0003_migrate_existing_measurements.py
    │   └── 0004_alter_measurement_refrigerator_and_incident_models.py
    ├── ml/
    │   ├── rf_temp_15m_c1.joblib   # Modèle C1 actif (1 867 705 octets)
    │   └── rf_temp_15m.joblib      # Ancien artefact V1 (1 686 798 octets)
    ├── templates/DHT/dashboard.html
    ├── static/DHT/
    │   ├── css/dashboard.css
    │   └── js/dashboard.js
    └── tests.py                    # 13 classes, 75 méthodes de test
```

---

## 3. Tableau comparatif des 12 parties

Statuts autorisés uniquement : `DÉJÀ FAIT`, `INCOMPLET`, `ABSENT`, `À VÉRIFIER`.

| Fonction demandée | État actuel | Fichiers concernés | Écart constaté | Action proposée |
|---|---|---|---|---|
| **1.1** Connexion & déconnexion par session (username / mot de passe) | **DÉJÀ FAIT** | [DHT/api.py](../../DHT/api.py#L384-L448), [dashboard.html](../../DHT/templates/DHT/dashboard.html#L287-L312), [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L698-L746) | Aucun sur la mécanique login/logout Django session. | Conserver `LoginAPIView` et `LogoutAPIView`. |
| **1.2** Trois rôles (`TECHNICIAN`, `MANAGER`, `CEO`) | **DÉJÀ FAIT** | [DHT/models.py](../../DHT/models.py#L5-L11), [DHT/notifications.py](../../DHT/notifications.py#L37-L41) | Groupes existants en base et utilisés partout. | Conserver `RoleChoices` et les 3 groupes Django. |
| **1.3** Toutes les pages privées nécessitent une authentification | **INCOMPLET** | [DHT/views.py](../../DHT/views.py#L5-L8), [DHT/api.py](../../DHT/api.py#L180-L380) | `dashboard_view` et tous les `GET` (`/api/dashboard/`, `/api/measurements/`, `/api/measurements/export/csv/`, `/api/incidents/`, `/list/`) sont accessibles anonymement (`AllowAny` par défaut). | Protéger les vues privées (`login_required` / page login dédiée ou blocage non authentifié) et `IsAuthenticated` sur les API privées du dashboard/archivage. |
| **1.4** Barre supérieure avec initiale, nom, rôle, liens Suivi & Archivage | **INCOMPLET** | [dashboard.html](../../DHT/templates/DHT/dashboard.html#L11-L44), [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L105-L137) | Affiche `username (role)` dans `#auth-status-text`, mais sans pastille/initiale dédiée et sans liens/vues séparées **Suivi** et **Archivage** (tout est sur la même page). | Ajouter la pastille d'initiale et la navigation **Suivi** / **Archivage** (routes/onglets distincts). |
| **1.5** Thème clair/sombre | **ABSENT** | [dashboard.html](../../DHT/templates/DHT/dashboard.html), [dashboard.css](../../DHT/static/DHT/css/dashboard.css#L1-L18), [dashboard.js](../../DHT/static/DHT/js/dashboard.js) | Seul un thème clair statique (`:root`) existe. | Ajouter bouton bascule clair/sombre, variables CSS `[data-theme="dark"]`, persistance `localStorage` et rafraîchissement des thèmes ECharts. |
| **1.6** Commande de création des 3 comptes démo avec mots de passe depuis `.env` | **ABSENT** | `DHT/management/commands/`, [`.env.example`](../../.env.example) | Aucune commande de création de comptes démo ; aucune variable mot de passe démo dans `.env.example`. | Créer une commande Django idempotente lisant usernames/emails/mots de passe/chat_ids depuis `.env`. |
| **2.1** Modèle `Measurement` (`Releve`) avec champ `source` (réel / simulation) | **INCOMPLET** | [DHT/models.py](../../DHT/models.py#L56-L88) | Possède `temperature`, `humidity`, `recorded_at`, mais **aucun champ `source`** séparant mesures réelles et simulées. | Ajouter `source` (`REAL` par défaut / `SIMULATION`) sur `Measurement` via migration additive non destructive. |
| **2.2** Modèle `Incident` avec `source` et séparation réel / simulation | **INCOMPLET** | [DHT/models.py](../../DHT/models.py#L90-L194) | Possède `opened_at`, `closed_at`, `min_temp_observed`, `max_temp_observed`, `out_of_range_count`, `status`, mais **pas de champ `source`** ni contrainte d'unicité `OPEN` par `(refrigerator, source)`, ni gravité temporelle (`>= 5 h`). | Ajouter `source` (`REAL` par défaut) sur `Incident` et adapter la contrainte `unique_open_incident_per_refrigerator` sur `(refrigerator, source)`. |
| **2.3** Équivalent `Operateur` (utilisateur, rôle, email, `telegram_chat_id`) | **INCOMPLET** | [DHT/notifications.py](../../DHT/notifications.py#L53-L83), [projet/settings.py](../../projet/settings.py#L204-L208) | Utilisateur + groupe + email gérés par `auth.User`/`Group`, mais `telegram_chat_id` existe uniquement par rôle dans `.env` sans champ/modèle en base visible dans Admin. | Ajouter un profil léger lié en `OneToOneField(User)` (ou champ `telegram_chat_id`) consultable dans Django Admin avec fallback `.env`. |
| **2.4** Modèle `Acknowledgment` (`AccuseReception`) unique par incident et rôle | **INCOMPLET** | [DHT/models.py](../../DHT/models.py#L197-L220), [DHT/api.py](../../DHT/api.py#L451-L483) | Possède `incident`, `role_at_ack`, `user`, `acknowledged_at`, mais **aucune contrainte d'unicité `(incident, role_at_ack)`** ni blocage API si le rôle a déjà acquitté. | Ajouter `UniqueConstraint(fields=["incident", "role_at_ack"])` (après vérification de cohérence) et contrôle explicite dans `IncidentAckAPIView`. |
| **2.5** Modèle `Comment` (`Commentaire` : incident, auteur, texte, date) | **DÉJÀ FAIT** | [DHT/models.py](../../DHT/models.py#L223-L235), [DHT/api.py](../../DHT/api.py#L486-L506) | Opérationnel pour tout opérateur authentifié (`OPEN`, `CLOSED`, `ARCHIVED`). | Conserver `Comment` (enrichir uniquement `CommentSerializer` avec le rôle). |
| **2.6** Modèle `Notification` (`Envoi` : incident, relevé, rôle, canal, résultat, erreur, date) | **INCOMPLET** | [DHT/models.py](../../DHT/models.py#L238-L345) | Manque FK optionnelle `measurement` (relevé déclencheur), canal `SIMULATION`, statut `SIMULATED`, et la contrainte `unique_sent_notification_per_event` bloque l'envoi à chaque relevé hors plage. | Étendre `Notification` (FK `measurement`, canal `SIMULATION`, statut `SIMULATED`, index/contrainte par `(incident, measurement, role, channel)`). |
| **2.7** Modèle singleton `Reglages` (`t_min=2`, `t_max=8`, `periode=1200`, `mode_simulation`, `alertes_reelles`) | **ABSENT** | [DHT/models.py](../../DHT/models.py), [projet/settings.py](../../projet/settings.py#L211) | Aucun modèle `Reglages` en base ; `min_temp`/`max_temp` sont sur `Refrigerator` et `MEASUREMENT_INTERVAL_MINUTES=20` dans `settings.py`. | Créer le modèle singleton `Reglages` synchronisé avec la configuration par défaut (`2`, `8`, `1200`) et éditable dans Admin. |
| **2.8** Consultation/modification appropriée dans Django Admin | **INCOMPLET** | [DHT/admin.py](../../DHT/admin.py#L1-L264) | Les 7 modèles existants sont bien enregistrés (5 journaux en lecture seule), mais `Reglages` et le profil opérateur (`telegram_chat_id`) n'existent pas encore. | Enregistrer `Reglages` (singleton, sans suppression) et le profil opérateur dans `DHT/admin.py`. |
| **3.1** Endpoint capteur `POST /api/releves/` + clé API en en-tête HTTP + refus sans clé | **ABSENT** | [DHT/urls.py](../../DHT/urls.py), [DHT/api.py](../../DHT/api.py#L187-L204) | Seul `POST /post/` existe, sans aucune vérification de clé API (`AllowAny`). | Ajouter `POST /api/releves/` protégé par en-tête HTTP (`X-API-Key` lue depuis `.env`), refusant `401/403` si clé absente/invalide ; conserver `/post/` et `/list/`. |
| **3.2** Validation stricte des champs et valeurs physiquement impossibles | **INCOMPLET** | [DHT/services.py](../../DHT/services.py#L118-L129) | `_parse_finite_float` vérifie fini/non booléen, mais accepte `humidity=-50` ou `humidity=250` ou `temperature=5000`. | Ajouter des bornes physiques strictes (ex. `temperature ∈ [-50, 100]` ou plausible DHT11, `humidity ∈ [0, 100]`) dans l'ingestion API. |
| **3.3** Retour de la période de mesure au capteur dans la réponse | **ABSENT** | [DHT/api.py](../../DHT/api.py#L187-L204), [DHT/serializers.py](../../DHT/serializers.py#L6-L18) | `POST /post/` ne retourne ni `period_seconds` ni consigne de période. | Retourner la période réelle configurée (`1200` s ou `Reglages.periode`) dans la réponse de `POST /api/releves/`. |
| **3.4** Conservation des anciens endpoints `/post/` et `/list/` | **DÉJÀ FAIT** | [DHT/urls.py](../../DHT/urls.py#L20-L21), [DHT/api.py](../../DHT/api.py#L180-L204) | Testés dans `LegacyCompatibilityTests` (`5/5 OK`). | Maintenir sans rupture (ou documenter le maintien). |
| **3.5** Code Arduino ESP8266/ESP32 (DHT11, WiFi, HTTP POST + retry) | **ABSENT** | Aucun fichier `.ino` (seulement [AUDIT_PREPARATION_ESP8266.md](../archives/AUDIT_PREPARATION_ESP8266.md)) | Aucun sketch Arduino livré dans le projet. | Fournir un sketch `.ino` prêt pour `POST /api/releves/` avec `X-API-Key`, lecture de `periode`, et nouvel essai HTTP. |
| **4.1** Mode simulation complet (20 s = 20 min, anti-doublon multi-onglets, cycle 15 T°/15 H, bandeau, séparation stricte réel/simulé) | **ABSENT** | [DHT/services.py](../../DHT/services.py), [DHT/api.py](../../DHT/api.py), [dashboard.js](../../DHT/static/DHT/js/dashboard.js) | Aucune logique de simulation ni en base, ni en API, ni en UI. | Implémenter moteur de simulation côté serveur (tableau exact 15 valeurs, verrou temporel `20 s` côté DB, `source='SIMULATION'`, sans toucher à la période capteur) + déclencheur & bandeau UI. |
| **5.1** Traitement unique dans une transaction atomique globale (`ingest` + incident + source) | **INCOMPLET** | [DHT/services.py](../../DHT/services.py#L36-L110), [L196-L240](../../DHT/services.py#L196-L240) | `Measurement.objects.create` et `Incident` ont deux transactions distinctes, et l'ingestion ne gère pas la `source`. | Regrouper création mesure + gestion incident (par `source`) dans une transaction atomique unique, avec isolation des erreurs d'envoi externe après commit. |
| **5.2** Règles seuils `2–8 °C` (`2` et `8` conformes), ouverture compteur `1`, min/max, clôture, reset à `1` | **DÉJÀ FAIT** | [DHT/services.py](../../DHT/services.py#L22-L110), [DHT/tests.py](../../DHT/tests.py#L564-L717) | Conforme pour `Refrigerator` (`FRIGO-01` à `2.0..8.0`). | Conserver la logique métier et l'étendre au cloisonnement par `source`. |
| **5.3** Un seul incident ouvert à la fois par `source` | **INCOMPLET** | [DHT/models.py](../../DHT/models.py#L168-L173), [DHT/services.py](../../DHT/services.py#L52-L102) | Unicité actuelle par `refrigerator` uniquement (un incident simulé bloquerait/fusionnerait avec un incident réel). | Passer la contrainte et les requêtes sur `(refrigerator, source)`. |
| **5.4** Gravité temporelle (`Gravité élevée` si durée `>= 5 h`, sinon `Moins de 5 h`) | **ABSENT** | [DHT/models.py](../../DHT/models.py#L103-L106), [DHT/serializers.py](../../DHT/serializers.py#L64-L90) | `Incident.Severity` indique seulement `LOW_TEMP` / `HIGH_TEMP` ; aucune logique ni affichage `5 h`. | Ajouter le calcul/propriété de gravité temporelle (`>= 18000 s` → `Gravité élevée`, sinon `Moins de 5 h`) tout en conservant le sens thermique (`LOW_TEMP`/`HIGH_TEMP`). |
| **6.1** Escalade par compteur hors plage (`1–3` Tech, `4–6` Tech+Mgr, `>=7` Tech+Mgr+CEO) à chaque relevé hors plage même après ACK | **ABSENT** | [DHT/notifications.py](../../DHT/notifications.py#L17-L21), [L247-L303](../../DHT/notifications.py#L247-L303) | Architecture actuelle purement temporelle (`0s / 1h / 2h`), 1 seul envoi réussi par niveau sans répéter aux niveaux inférieurs. | Remplacer/adapter `process_incident_escalations()` selon `out_of_range_count` (`1..3`, `4..6`, `>=7`) et envoyer à chaque relevé hors plage même après ACK. |
| **6.2** Intégrations Gmail (App Password) & Telegram (Bot) + secrets dans `.env` | **DÉJÀ FAIT** | [projet/settings.py](../../projet/settings.py#L183-L208), [DHT/notifications.py](../../DHT/notifications.py#L168-L195) | Mécanismes `MAILERS` (`smtp.gmail.com:587` TLS) et `telebot` en place, secrets isolés dans `.env`. | Conserver les deux canaux existants. |
| **6.3** Validation réelle de l'envoi Gmail SMTP hors mock | **À VÉRIFIER** | [DHT/notifications.py](../../DHT/notifications.py#L168-L179), [AUDIT_FINAL_GLOBAL_APRES_TESTS.md](./AUDIT_FINAL_GLOBAL_APRES_TESTS.md#L69) | Tous les tests Email effectués jusqu'ici ont mocké `send_mail` (`Telegram` a déjà été testé en réel). | Exécuter un test d'envoi Gmail réel contrôlé (sur base isolée ou option démo one-shot) avec les identifiants `.env`. |
| **6.4** Contenu des alertes (température, plage, début, durée, numéro, lien incident) | **INCOMPLET** | [DHT/notifications.py](../../DHT/notifications.py#L224-L244) | Contient min/max observés, plage, sévérité et `#pk`, mais **omet** T° exacte du relevé courant, heure de début (`opened_at`), durée et URL vers l'incident. | Enrichir `_build_alert_message()` avec ces 4 informations (URL configurable via `.env` ou `SITE_URL`). |
| **6.5** En simulation : aucun envoi réel + journal canal `Simulation` / résultat `Simulé` | **ABSENT** | [DHT/notifications.py](../../DHT/notifications.py), [DHT/models.py](../../DHT/models.py#L247-L259) | Non implémenté. | En mode simulation (hors option one-shot), court-circuiter SMTP/Telegram et créer `Notification(..., channel="SIMULATION", delivery_status="SIMULATED")`. |
| **6.6** Option admin « Envoyer les alertes de démonstration une fois » (vrais envois aux relevés 1, 4, 7 puis reset auto) | **ABSENT** | `Reglages` inexistant, [DHT/notifications.py](../../DHT/notifications.py) | Non implémenté. | Ajouter `alertes_reelles` sur `Reglages` et déclencher vrais envois aux compteurs `1`, `4`, `7` sur le prochain incident simulé avant remise à `False`. |
| **6.7** Résilience : échec d'envoi ne bloque jamais relevé ni incident | **DÉJÀ FAIT** | [DHT/services.py](../../DHT/services.py#L230-L238), [DHT/notifications.py](../../DHT/notifications.py#L196-L212) | Isolé et journalisé en `FAILED` avec masquage des secrets. | Conserver ce mécanisme lors du passage aux alertes par relevé. |
| **7.1** Dashboard : mise à jour auto sans rechargement + conservation du commentaire en cours de saisie | **DÉJÀ FAIT** | [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L807-L819), [L772-L804](../../DHT/static/DHT/js/dashboard.js#L772-L804) | Poll toutes les `15 s` sans toucher aux `<textarea>` non soumis. *(À couvrir par un test UI dédié si souhaité).* | Conserver (et ajouter un test explicite si pertinent). |
| **7.2** Badges `Simulation`, `Relevé reçu` et `Capteur hors ligne` (`> 2` périodes sans relevé) | **ABSENT** | [DHT/api.py](../../DHT/api.py#L240-L295), [dashboard.html](../../DHT/templates/DHT/dashboard.html#L49-L89) | Aucun calcul de `> 2 * periode` ni badge `Simulation` / `Relevé reçu`. | Calculer `is_offline` côté backend (`now - last_recorded_at > 2 * periode`) et afficher les 3 badges en UI. |
| **7.3** Carte température (valeur, état, seuils, **mini-courbe**, **temps écoulé**, **bouton afficher/masquer**) | **INCOMPLET** | [dashboard.html](../../DHT/templates/DHT/dashboard.html#L51-L58), [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L161-L216) | Valeur, badge et seuils présents ; **manquent** mini-courbe sparkline, temps écoulé depuis le dernier relevé et bouton afficher/masquer la courbe. | Compléter la carte température avec ces 3 éléments UI. |
| **7.4** Carte humidité, carte prévision IA +15 min, historique des mesures | **DÉJÀ FAIT** | [dashboard.html](../../DHT/templates/DHT/dashboard.html#L60-L89), [L250-L279](../../DHT/templates/DHT/dashboard.html#L250-L279) | Opérationnel et vérifié en navigateur. | Conserver et enrichir la carte IA (cf. partie 9). |
| **7.5** Carte incident verte (sans incident) / rouge complète (numéro, durée, min/max, début, compteur) | **INCOMPLET** | [dashboard.html](../../DHT/templates/DHT/dashboard.html#L92-L137), [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L263-L329) | Sans incident = bannière neutre grise (pas carte verte) ; avec incident = **manque** heure de début (`opened_at`) visible et style carte rouge franc. | Passer l'état sain en carte verte et afficher `opened_at` + style alerte rouge sur incident ouvert. |
| **7.6** Accusés `X/3` avec dates ou « En attente » + bouton limité au rôle connecté | **INCOMPLET** | [dashboard.html](../../DHT/templates/DHT/dashboard.html#L139-L154), [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L311-L319) | Affiche une liste plate sans compteur `X/3` par rôle, sans mention « En attente » et sans masquage/blocage du bouton si le rôle connecté a déjà acquitté. | Afficher les 3 lignes de rôles (`X/3`, date ou « En attente ») et n'autoriser le bouton ACK que pour le rôle de l'utilisateur s'il n'a pas encore acquitté. |
| **7.7** Commentaires avec auteur, **rôle** et date | **INCOMPLET** | [DHT/serializers.py](../../DHT/serializers.py#L57-L61), [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L321-L328) | `CommentSerializer` expose `username` et `created_at`, mais **pas le rôle** de l'auteur. | Ajouter `author_role` dans `CommentSerializer` et l'afficher dans `dashboard.js`. |
| **8.1** Graphiques ECharts (courbe T° zone verte 2–8 °C + seuils, humidité, tooltip, zoom molette/poignées, export CSV) | **DÉJÀ FAIT** | [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L331-L435), [DHT/api.py](../../DHT/api.py#L341-L381) | Conforme (`markArea`, `markLine`, `dataZoom` inside + slider, CSV BOM). | Conserver. |
| **8.2** Export PNG réel des graphiques dans le navigateur | **À VÉRIFIER** | [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L622-L635), [dashboard.html](../../DHT/templates/DHT/dashboard.html#L180-L181) | Fonction `exportChartPng()` + `toolbox.saveAsImage` implémentées, mais téléchargement réel jamais vérifié en navigateur (`AUDIT_FINAL_GLOBAL_APRES_TESTS.md`). | Tester le clic réel et la validité du fichier `.png` téléchargé. |
| **8.3** Filtres `1 h`, `6 h`, `24 h`, `7 j` et `Tout` | **INCOMPLET** | [dashboard.html](../../DHT/templates/DHT/dashboard.html#L25-L31), [DHT/api.py](../../DHT/api.py#L36-L41) | Propose `1h, 24h, 7d, 30d, all`, mais **`6h` est absent**. | Ajouter `6h` dans `RANGE_DELTAS` et le `<select id="range-select">` (en gardant `30d` si compatible). |
| **8.4** Sélection de zone et réinitialisation | **INCOMPLET** | [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L358-L435) | Zoom souris/curseur présent, mais **pas** d'outil de sélection de zone (`toolbox.feature.dataZoom`) ni bouton/outil de réinitialisation (`restore`). | Activer `dataZoom` + `restore` dans `toolbox` / bouton dédié de réinitialisation. |
| **8.5** Statistiques de la zone visible (période, nb relevés, min, moy, max) | **ABSENT** | [dashboard.js](../../DHT/static/DHT/js/dashboard.js), [dashboard.html](../../DHT/templates/DHT/dashboard.html) | Aucun calcul ni panneau de statistiques dynamiques sur la fenêtre zoomée. | Calculer sur événement ECharts `datazoom` (et init) les stats de la tranche visible et les afficher sous les graphiques. |
| **9.1** Modèle C1 `RandomForestRegressor` conservé (inputs, `joblib`, split chrono, MAE/RMSE, message indisponible) | **DÉJÀ FAIT** | [DHT/ml_service.py](../../DHT/ml_service.py), [DHT/ml_features_c1.py](../../DHT/ml_features_c1.py), [rf_temp_15m_c1.joblib](../../DHT/ml/rf_temp_15m_c1.joblib) | Opérationnel (sauf réentraînement interdit). | Conserver intact le `.joblib` existant et `ml_service.py`. |
| **9.2** Adaptation de l'échelle temporelle en simulation & commande Django d'entraînement | **INCOMPLET** | [DHT/ml_service.py](../../DHT/ml_service.py#L121-L124), [DHT/ml_train_c1.py](../../DHT/ml_train_c1.py) | `ml_service.py` rejette `dt ≈ 0.33 min` en simulation (`20 s = 20 min` simulées) et l'entraînement n'est pas exposé comme sous-commande `manage.py`. | Projeter les `20 s` simulées en `dt_minutes = 20.0` (ou horodatage simulé) lors d'une prédiction de simulation et ajouter une commande `manage.py` appelant `ml_train_c1.py`. |
| **9.3** Badges IA vert/rouge selon plage `2–8 °C`, message T° réelle déjà hors plage, mention « IA expérimentale » | **ABSENT** | [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L218-L234), [dashboard.html](../../DHT/templates/DHT/dashboard.html#L82-L88) | Badge reste toujours vert (`"Active"`) même si la prévision vaut `11 °C` ; aucun message si T° réelle hors plage ; aucune mention « IA expérimentale ». | Appliquer `badge-ok`/`badge-alert` sur `2–8 °C`, message contextuel si T° actuelle hors plage et libellé « IA expérimentale ». |
| **10.1** Liste archivage (début, fin, durée, état, gravité `5 h`, accusés `X/3`), filtres `Tous`/`Clôturés`, compteurs | **INCOMPLET** | [dashboard.html](../../DHT/templates/DHT/dashboard.html#L197-L230), [dashboard.js](../../DHT/static/DHT/js/dashboard.js#L480-L555) | Manquent : colonne `closed_at`, gravité temporelle (`>= 5 h`), ratio `X/3` ACK par rôle, et **compteurs** incidents en cours / clôturés. | Enrichir `IncidentDetailSerializer` + réponse `/api/incidents/` (compteurs) + tableau et filtres Archivage. |
| **10.2** Détail incident complet (durée, T° min/max, début, fin, ACK, commentaires et **journal des alertes**) | **INCOMPLET** | [DHT/serializers.py](../../DHT/serializers.py#L93-L108), [dashboard.html](../../DHT/templates/DHT/dashboard.html#L232-L256) | Détail n'affiche ni bloc récapitulatif `durée / min-max / début / fin` ni le **journal des alertes** (`Notification`). | Sérialiser les `notifications` liées et les afficher avec la fiche complète de détail. |
| **10.3** Persistance et consultation après clôture / archivage | **DÉJÀ FAIT** | [DHT/models.py](../../DHT/models.py#L140-L189), [DHT/api.py](../../DHT/api.py#L509-L588) | `CLOSED → ARCHIVED` préserve toutes les relations (`PROTECT`). | Conserver. |
| **11.1** Tests : `2 °C` et `8 °C` conformes | **DÉJÀ FAIT** | [DHT/tests.py](../../DHT/tests.py#L564-L576) | `test_normal_temperatures_create_no_incident` teste explicitement `(2.0, 5.0, 8.0)`. | Conserver. |
| **11.2** Tests : `1,9 °C` et `8,1 °C` hors plage | **INCOMPLET** | [DHT/tests.py](../../DHT/tests.py#L578-L616) | Teste `1.5 °C` et `9.5 °C`, pas exactement les bornes `1.9 °C` et `8.1 °C`. | Ajouter des tests aux limites exactes `1.9` et `8.1`. |
| **11.3** Tests : cycle simulé (9 hors plage, min `8,4`, max `11,2`, clôture `7,1`), Manager au 4e, CEO au 7e, unicité ACK par rôle, clé API refusée, page privée refusée | **ABSENT** | [DHT/tests.py](../../DHT/tests.py) | Ces 5 scénarios/règles ne sont pas encore implémentés ni testés (API et pages GET sont publiques, ACK multi-rôle autorisé, pas de simulation). | Implémenter les tests correspondants sur base de test isolée après chaque évolution. |
| **11.4** Test : pas d'alerte prématurée | **INCOMPLET** | [DHT/tests.py](../../DHT/tests.py#L139-L180) | Vérifie non-escalade avant `1 h`/`2 h`, pas avant les seuils de compteur `4` et `7`. | Adapter/compléter le test sur compteur `< 4` et `< 7`. |
| **11.5** Test : échec Gmail ou Telegram sans blocage d'enregistrement | **DÉJÀ FAIT** | [DHT/tests.py](../../DHT/tests.py#L432-L454) | `test_notification_error_does_not_rollback_measurement_or_incident_and_masks_token`. | Conserver et re-valider avec la nouvelle logique d'escalade. |
| **12.1** `requirements.txt` et `.env.example` sans secret | **DÉJÀ FAIT** | [requirements.txt](../../requirements.txt), [`.env.example`](../../.env.example) | `requirements.txt` complet ; `.env.example` documenté sans secret. | Compléter `.env.example` avec `API_KEY` capteur et variables comptes démo lors des évolutions. |
| **12.2** `README.md` en français à jour (install, démo, IA, PythonAnywhere) | **INCOMPLET** | [README.md](../../README.md) | Décrit encore la version TP1 (`> 25 °C`, `/list/`, `/post/`) ; ignore dashboard, rôles, simulation, IA C1 et PythonAnywhere. | Mettre à jour `README.md` en fin de chantier. |
| **12.3** Commande de préparation de démonstration (comptes, réglages, cycle complet) | **ABSENT** | `DHT/management/commands/` | Aucune commande `prepare_demo` / équivalente. | Créer une commande Django dédiée après validation des modèles `Reglages` et `simulation`. |

---

## 4. Fichiers concernés par chaque fonctionnalité

- **Authentification & rôles :** [DHT/views.py](../../DHT/views.py), [DHT/api.py](../../DHT/api.py#L384-L448), [DHT/models.py](../../DHT/models.py#L5-L11), [dashboard.html](../../DHT/templates/DHT/dashboard.html), [dashboard.js](../../DHT/static/DHT/js/dashboard.js).
- **Modèles, migrations & Admin :** [DHT/models.py](../../DHT/models.py), `DHT/migrations/0001..0004`, [DHT/admin.py](../../DHT/admin.py).
- **API capteur & compatibilité historique :** [DHT/urls.py](../../DHT/urls.py), [DHT/api.py](../../DHT/api.py#L180-L204), [DHT/serializers.py](../../DHT/serializers.py#L6-L18), [DHT/services.py](../../DHT/services.py).
- **Incidents & escalades/notifications :** [DHT/services.py](../../DHT/services.py#L22-L117), [DHT/notifications.py](../../DHT/notifications.py), [check_incident_escalations.py](../../DHT/management/commands/check_incident_escalations.py), [projet/settings.py](../../projet/settings.py#L183-L208).
- **Dashboard Suivi, Graphiques ECharts & Archivage :** [dashboard.html](../../DHT/templates/DHT/dashboard.html), [dashboard.css](../../DHT/static/DHT/css/dashboard.css), [dashboard.js](../../DHT/static/DHT/js/dashboard.js), [DHT/api.py](../../DHT/api.py#L207-L588), [DHT/serializers.py](../../DHT/serializers.py).
- **Intelligence artificielle :** [DHT/ml_service.py](../../DHT/ml_service.py), [DHT/ml_features_c1.py](../../DHT/ml_features_c1.py), [DHT/ml_train_c1.py](../../DHT/ml_train_c1.py), [rf_temp_15m_c1.joblib](../../DHT/ml/rf_temp_15m_c1.joblib).
- **Tests & Documentation :** [DHT/tests.py](../../DHT/tests.py), [README.md](../../README.md), [`.env.example`](../../.env.example), [requirements.txt](../../requirements.txt).

---

## 5. Fonctionnalités déjà opérationnelles

1. Authentification session (`LoginAPIView`, `LogoutAPIView`, `CurrentUserAPIView`) et groupes `TECHNICIAN`, `MANAGER`, `CEO`.
2. Modèles `Refrigerator`, `Sensor`, `Measurement`, `Incident`, `Acknowledgment`, `Comment`, `Notification` avec contraintes d'intégrité SQL et Django Admin configuré (`5` journaux en lecture seule).
3. Pipeline unique d'ingestion `ingest_measurement()` utilisé par `POST /post/` et par le prototype MQTT (`paho-mqtt`).
4. Gestion thermique des incidents réels (`2–8 °C`, compteur `out_of_range_count`, min/max observés, clôture auto, durée exacte, archivage `CLOSED → ARCHIVED`).
5. Commentaires horodatés multi-opérateurs utilisables aussi après clôture (`OPEN`/`CLOSED`/`ARCHIVED`) sans perte lors du rafraîchissement auto (`15 s`).
6. Intégrations Gmail SMTP (`MAILERS` Django `6.1`) et Telegram (`pyTelegramBotAPI`), avec isolation totale des pannes d'envoi et masquage des secrets.
7. Graphiques ECharts (`T°` avec zone verte `2–8 °C` et lignes seuils, humidité, tooltip, zoom molette + curseur) et export CSV UTF-8 protégé contre l'injection de formules.
8. Service d'inférence IA C1 (`RandomForestRegressor`, `.joblib` chargé en mémoire, repli `None` non bloquant).
9. Suite de `75` tests automatisés existante et configuration de sécurisation Django (`TASK 1`–`3`) prête pour HTTPS PythonAnywhere.

---

## 6. Fonctionnalités incomplètes ou absentes

### Écarts structurels majeurs (changements de règle métier par rapport au code actuel)
1. **Règle d'escalade des alertes inversée :** le code actuel escalade **par durée** (`0 s / 1 h / 2 h`) et **1 fois par niveau** ; le cahier des charges exige **par compteur hors plage** (`1–3` Tech, `4–6` Tech+Mgr, `>=7` Tech+Mgr+CEO) **à chaque relevé hors plage**, même après ACK.
2. **Unicité des ACK par rôle :** le code et le test actuel (`test_ack_open_incident_multiple_acks_and_refuse_closed_incident`) autorisent plusieurs ACK du même rôle ; le cahier des charges impose **1 seul ACK par incident et par rôle** et bouton réservé au rôle connecté.
3. **Accès anonyme aux pages et lectures :** `/` et `GET /api/*` sont aujourd'hui publics ; le cahier des charges impose l'authentification sur toutes les pages privées.
4. **Clé API capteur et route `/api/releves/` :** `POST /post/` est aujourd'hui sans clé API ; le cahier des charges demande `POST /api/releves/` avec clé API dans un en-tête HTTP et retour de la période.
5. **Système complet de simulation et modèle `Reglages` :** totalement absents.

### Manques fonctionnels et UI restants
- Thème clair/sombre, navigation séparée **Suivi** / **Archivage**, pastille initiale en barre supérieure.
- Badges `Simulation`, `Relevé reçu`, `Capteur hors ligne` (`> 2` périodes).
- Mini-courbe, temps écoulé et bouton afficher/masquer sur la carte température.
- Carte verte sans incident, heure de début et gravité temporelle (`>= 5 h` vs `Moins de 5 h`).
- Ratio ACK `X/3` par rôle (`En attente` / date), rôle de l'auteur dans les commentaires.
- Filtre `6 h`, sélection de zone/réinitialisation, statistiques dynamiques de zone visible sur ECharts.
- Adaptation IA en simulation (`20 s → 20 min`), badge vert/rouge selon `2–8 °C`, message si T° réelle hors plage, mention « IA expérimentale », sous-commande `manage.py` d'entraînement.
- Panneau Archivage enrichi (`closed_at`, gravité `5 h`, `X/3`, compteurs en cours/clôturés, journal des alertes dans le détail).
- Commandes Django `create_demo_accounts` / `prepare_demo`, sketch Arduino `.ino`, mise à jour `README.md`.

---

## 7. Problèmes techniques et risques

1. **Changement de modèle d'escalade (`temps` vs `compteur`) :** modifier `DHT/notifications.py` et les contraintes de `Notification` impactera directement les tests existants de `ColdChainNotificationTests` et le rôle de `check_incident_escalations` (si l'escalade est déclenchée par relevé hors plage plutôt que par temps écoulé, `check_incident_escalations` n'aura plus d'escalade horaire `1 h`/`2 h` sauf s'il faut conserver un rattrapage).
2. **Contrainte `unique_sent_notification_per_event` dans `DHT/models.py` :** aujourd'hui, elle interdit strictement un second envoi `SENT` pour le même `(incident, ALERT, level, channel, recipient_address)`. Pour envoyer une alerte **à chaque relevé hors plage**, cette contrainte devra évoluer vers une unicité par relevé (`measurement`) — tout en restant idempotente contre les doublons de traitement d'un même relevé.
3. **Coexistence IA C1 et simulation (`20 s` = `20 min`) :** en simulation rapide, l'écart réel `recorded_at` entre deux mesures est `20 s` (`0,33 min`), ce que `ml_service.py` rejette (`None`). Sans projection temporelle dédiée (sans falsifier `recorded_at`), la carte IA afficherait « Prévision indisponible » pendant toute la simulation.
4. **Incompatibilité du test existant `test_ack_open_incident_multiple_acks_and_refuse_closed_incident` :** si l'on ajoute l'unicité `(incident, role_at_ack)`, tout test envoyant 2 ACK d'un même rôle devra être ajusté proprement.
5. **Envoi Gmail SMTP réel non encore prouvé :** l'absence de test SMTP sans mock laisse un risque de configuration/auth à valider en réel.
6. **Séparation des endpoints `/post/` et `/api/releves/` :** laisser `/post/` sans clé API en production exposerait une faille de contournement si `/api/releves/` est protégé par clé API (à clarifier avec vous lors de l'étape API : garder `/post/` en dev/test rétrocompatible ou lui appliquer/documenter une protection).

---

## 8. Doublons éventuels dans les modèles

| Besoin du cahier des charges | Modèle existant dans `DHT/models.py` | Risque de doublon & recommandation |
|---|---|---|
| `Releve` | `Measurement` (+ alias `Dht11 = Measurement`) | **Ne pas créer `Releve`.** Enrichir `Measurement` avec `source` (`REAL`/`SIMULATION`). |
| `Incident` | `Incident` | **Ne pas dupliquer.** Ajouter `source` (`REAL`/`SIMULATION`) sur `Incident`. |
| `Operateur` | `auth.User` + `auth.Group` | **Ne pas remplacer `User`.** Ajouter un profil `OperatorProfile` (`OneToOneField(User)`) avec `telegram_chat_id` (optionnel, fallback `.env`). |
| `AccuseReception` | `Acknowledgment` | **Ne pas créer `AccuseReception`.** Ajouter la contrainte d'unicité `(incident, role_at_ack)` sur `Acknowledgment`. |
| `Commentaire` | `Comment` | **Aucun doublon à créer** (`Comment` correspond déjà exactement). |
| `Envoi` | `Notification` | **Ne pas créer `Envoi`.** Étendre `Notification` (`measurement` FK nullable, `Channel.SIMULATION`, `DeliveryStatus.SIMULATED`). |
| `Reglages` | *(Aucun)* | Nouveau modèle légitime (singleton `Reglages`), en veillant à synchroniser ses valeurs par défaut (`2`, `8`, `1200`) avec `FRIGO-01` et `settings.MEASUREMENT_INTERVAL_MINUTES` pour éviter toute double source de vérité contradictoire. |
| Prototypes IA V1 (`ml_features.py`, `ml_train.py`, `rf_temp_15m.joblib`) | Coexistent avec C1 (`ml_features_c1.py`, `ml_train_c1.py`, `rf_temp_15m_c1.joblib`) | L'application utilise exclusivement C1 ; les fichiers V1 sont inactifs (à laisser intacts ou ignorer). |

---

## 9. Risques pour les données et migrations

1. **Migration des mesures et incidents existants :** `db.sqlite3` contient déjà `1` `Refrigerator`, `1` `Sensor` et `2` `Measurement`. Tout nouveau champ (`source`, `measurement` sur `Notification`) doit avoir une valeur par défaut (`default="REAL"`) ou `null=True` afin que la migration `0005+` soit **100 % additive** sans perte de données.
2. **Contrainte `unique_open_incident_per_refrigerator` :** modifier cette `UniqueConstraint` vers `(refrigerator, source)` implique un `RemoveConstraint` + `AddConstraint` dans une migration SQLite propre (`0005+`), sans toucher aux migrations `0001`–`0004` déjà appliquées.
3. **Contrainte `unique_acknowledgment_per_incident_role` :** sans danger sur `db.sqlite3` actuelle (`0` incident, `0` ACK), mais sur une base ayant déjà des doublons historiques, une vérification/migration de données serait requise.
4. **Sécurité IA :** ne jamais lancer `ml_train_c1.py` vers `DHT/ml/rf_temp_15m_c1.joblib` automatiquement lors des migrations ou des tests.

---

## 10. Plan de correction organisé en étapes indépendantes

Chaque étape ci-dessous est autonome, vérifiable par tests sur base isolée et soumise à votre validation avant passage à la suivante :

- **Étape 1 — Modèles, `Reglages`, migrations additives et Django Admin :**
  Ajouter `source` (`Measurement`, `Incident`), FK `measurement` + `SIMULATION`/`SIMULATED` (`Notification`), contrainte `(incident, role_at_ack)` (`Acknowledgment`), profil `telegram_chat_id`, singleton `Reglages` (`2`, `8`, `1200`, `mode_simulation`, `alertes_reelles`) et enregistrement Admin + commande `create_demo_accounts` (lecture `.env`).
- **Étape 2 — Sécurisation des vues privées & navigation auth :**
  Protéger les pages privées et API de lecture/archivage par authentification, ajouter pastille d'initiale, liens **Suivi** / **Archivage** et thème clair/sombre.
- **Étape 3 — API capteur `POST /api/releves/`, validation physique et sketch Arduino :**
  Ajouter `/api/releves/` avec en-tête clé API, bornes physiques `T°`/`H%`, retour de la période de mesure, conservation de `/post/` et `/list/` (selon règle de sécurité validée avec vous), et sketch `.ino` ESP8266/ESP32.
- **Étape 4 — Gestion atomique des incidents, gravité `5 h` et moteur d'escalade par compteur :**
  Transaction atomique complète par `source`, gravité temporelle (`>= 5 h` / `< 5 h`), escalade `1–3` / `4–6` / `>=7` à chaque relevé hors plage (même après ACK), messages enrichis avec lien, mode simulation (`Simulation`/`Simulé`) et option démo one-shot (`1`, `4`, `7`).
- **Étape 5 — Moteur de simulation (`20 s = 20 min`) + adaptation IA C1 :**
  Verrou temporel serveur anti-doublon multi-onglets, cycle exact de `15` températures et `15` humidités, bandeau « Simulation », projection temporelle C1 en simulation + badges vert/rouge + message si T° hors plage + « IA expérimentale » + sous-commande `manage.py` d'entraînement.
- **Étape 6 — UI Dashboard Suivi, Graphiques ECharts & Archivage :**
  Badges `Simulation` / `Relevé reçu` / `Hors ligne` (`> 2` périodes), mini-courbe & temps écoulé & bouton afficher/masquer T°, carte verte/rouge, ACK `X/3` limité au rôle connecté, rôle sur commentaires, filtre `6 h` + sélection/reset + stats zone visible ECharts, tableau/détail Archivage complets avec journal des alertes.
- **Étape 7 — Tests complets, commande `prepare_demo` et documentation (`README.md`) :**
  Couvrir les `9` scénarios obligatoires de la partie 11 + non-régression complète, vérifier export PNG et Gmail réel contrôlé, finaliser `README.md` en français et la commande de démonstration.

---

## 11. Tests à ajouter ou à compléter

Sur base isolée uniquement (en conservant les tests de non-régression pertinents et en adaptant ceux dont le cahier des charges modifie la règle métier) :
1. Bornes exactes : `2.0 °C` et `8.0 °C` conformes (déjà présent) + **`1.9 °C` et `8.1 °C` hors plage** (à ajouter).
2. **Validation physique** : rejet de températures/humidités physiquement impossibles (`humidity < 0` ou `> 100`, etc.).
3. **Cycle simulé complet** : 1 seul incident, `9` relevés hors plage, `min = 8.4`, `max = 11.2`, clôture à `7.1`, séparation stricte réel vs simulé, verrou `20 s` multi-onglets.
4. **Escalade par paliers de compteur** : alertes `1–3` (Technicien seul), `4–6` (Technicien + Manager), `>= 7` (Technicien + Manager + CEO), **pas d'alerte prématurée** au 3e relevé pour Manager ni au 6e pour CEO, envoi maintenu après ACK.
5. **Simulation & mode démo one-shot** : canal `Simulation` / résultat `Simulé` par défaut ; avec `alertes_reelles=True`, vrais envois uniquement aux relevés `1`, `4`, `7` puis réinitialisation automatique du drapeau.
6. **ACK par rôle** : un utilisateur ne peut acquitter que pour son rôle et ne peut pas acquitter deux fois pour le même rôle sur un incident.
7. **Sécurité API & pages privées** : `POST /api/releves/` refusé sans clé API valide ; page Suivi/Archivage et API privées refusées sans authentification.
8. **Résilience notifications** : échec Gmail ou Telegram ne bloque jamais l'enregistrement du relevé ou de l'incident (existant, à maintenir après refonte escalade).
9. **IA, gravité & UI API** : gravité `>= 5 h` vs `Moins de 5 h`, prédiction C1 en échelle simulée, statistiques de zone, non-régression `/list/` et `/post/`.

---

## 12. Estimation de la complexité de chaque étape

| Étape | Périmètre | Complexité estimée | Justification |
|---|---|---|---|
| **Étape 1** | Modèles, `Reglages`, migrations, Admin, comptes démo | **Moyenne** | Modifications additives multi-modèles + changement de contraintes `UniqueConstraint` sans perte de données. |
| **Étape 2** | Auth pages privées, topbar, Suivi/Archivage, thème | **Moyenne** | Adaptation UX propre (HTML/CSS/JS) et ajustement des permissions DRF/vues sans casser le CSRF. |
| **Étape 3** | API `/api/releves/` + clé API + bornes + Arduino `.ino` | **Faible à Moyenne** | Endpoint dédié réutilisant `ingest_measurement()` + sketch ESP8266/ESP32 autonome. |
| **Étape 4** | Incidents + escalade par compteur + simulation/one-shot | **Élevée** | Refonte du cœur d'escalade (`notifications.py` + `services.py`) et réécriture d'une partie des tests d'escalade existants. |
| **Étape 5** | Moteur simulation `20 s` + adaptation IA C1 | **Moyenne à Élevée** | Verrou concurrence multi-onglets côté serveur + prédiction C1 adaptée sans toucher au `.joblib`. |
| **Étape 6** | Dashboard Suivi enrichi, ECharts stats/zoom, Archivage | **Élevée** | Plusieurs évolutions front-end coordonnées (mini-courbe, ACK `X/3`, stats `dataZoom`, journal alertes). |
| **Étape 7** | Suite de tests complète, `prepare_demo`, `README.md` | **Moyenne** | Écriture des nouveaux scénarios de tests, vérification navigateur PNG/Gmail et documentation complète. |

---

## Résumé final de l'audit

Décompte exact des **`57` lignes** du tableau comparatif ci-dessus :
- **Nombre de fonctionnalités déjà faites (`DÉJÀ FAIT`) :** **`15`**
- **Nombre de fonctionnalités incomplètes (`INCOMPLET`) :** **`24`**
- **Nombre de fonctionnalités absentes (`ABSENT`) :** **`16`**
- **Nombre de fonctionnalités à vérifier (`À VÉRIFIER`) :** **`2`**

*(Total vérifié : `15 + 24 + 16 + 2 = 57` lignes.)*

### Les cinq priorités les plus importantes

1. **Refaire correspondre l'escalade des alertes et les ACK aux règles métier (`Étape 4` & `Étape 1`) :** passer de l'escalade temporelle (`0/1h/2h`, 1 fois) à l'escalade par compteur (`1–3` / `4–6` / `>=7` à chaque relevé hors plage), permettre les envois répétés dans `Notification`, et imposer `1` seul ACK par incident et par rôle.
2. **Introduire `source` (Réel / Simulation), le modèle singleton `Reglages` et la contrainte `(refrigerator, source)` (`Étape 1`) :** indispensable pour que la simulation, les incidents simulés et les seuils globaux coexistent sans jamais polluer les mesures réelles.
3. **Sécuriser les accès privés et l'ingestion capteur (`Étape 2` & `Étape 3`) :** exiger l'authentification sur le dashboard/archivage et leurs `GET`, et créer `POST /api/releves/` protégé par clé API HTTP avec bornes physiques et retour de période.
4. **Implémenter le moteur de simulation (`20 s = 20 min`, cycle 15 valeurs) et le raccorder proprement à l'IA C1 (`Étape 5`) :** avec verrou anti-doublon serveur multi-onglets, canal `Simulation`/`Simulé`, option one-shot `1/4/7` et badges IA vert/rouge `2–8 °C`.
5. **Compléter l'interface Suivi, ECharts et Archivage puis couvrir les 9 scénarios de tests obligatoires (`Étape 6` & `Étape 7`) :** mini-courbe T°, badges hors ligne/simulation, `X/3` ACK par rôle, filtre `6 h` + stats de zone visible, journal des alertes en archivage et validation réelle Gmail SMTP + export PNG.
