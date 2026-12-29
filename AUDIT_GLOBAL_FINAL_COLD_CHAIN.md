# AUDIT_GLOBAL_FINAL_COLD_CHAIN — Audit technique global de conformité

Audit technique global, strictement en lecture seule, évaluant l'état réel et vérifié du projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`) au regard du cahier des charges initial et des `16` axes de vérification demandés (`TASK 09`).

> **Note sur le cahier des charges source :** aucun fichier source original du cahier des charges (`PDF`, `DOCX`, etc.) n'est présent dans le répertoire `Projet_Labo_Temp` (vérifié sur l'arborescence complète). L'audit s'appuie donc exclusivement sur les exigences déjà documentées dans le dépôt ([AUDIT_FINAL_CONFORMITE_CAHIER_DES_CHARGES.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FINAL_CONFORMITE_CAHIER_DES_CHARGES.md), [README.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/README.md)) et sur les `16` vérifications demandées dans `TASK 09`, sans inventer aucune exigence supplémentaire.

> **Contraintes respectées :** aucun fichier applicatif modifié, aucune dépendance installée, `.env` et [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) inchangées, aucune migration créée, aucun réentraînement IA, aucune notification réelle envoyée, aucun matériel connecté, aucun commit ni push Git.

---

## 1. Synthèse générale

Depuis le premier audit global ([AUDIT_FINAL_CONFORMITE_CAHIER_DES_CHARGES.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FINAL_CONFORMITE_CAHIER_DES_CHARGES.md)), le projet a nettement progressé sur trois chantiers majeurs :

- **Django Admin complet :** les `7` modèles métier sont désormais enregistrés et testés dans [DHT/admin.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/admin.py), et un superutilisateur actif existe dans [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3).
- **Utilisateurs et groupes de rôles :** les `3` groupes `TECHNICIAN`, `MANAGER` et `CEO` (sans permissions différenciées, conformément au cahier des charges) ainsi que `4` comptes actifs (`1` superutilisateur + `1` utilisateur actif avec email valide par rôle) existent désormais en base réelle et sont couverts par des tests automatisés.
- **Prototype MQTT / Mosquitto (volet logiciel) :** les étapes 1 à 6 de [PLAN_IMPLEMENTATION_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/PLAN_IMPLEMENTATION_MQTT.md) sont implémentées (`paho-mqtt==2.2.0`, service partagé `ingest_measurement()` utilisé à l'identique par REST `/post/` et MQTT, validation JSON stricte, subscriber `run_mqtt_subscriber`, `15` tests unitaires mockés, test bout-en-bout local avec Mosquitto sur base isolée, guide [GUIDE_INTEGRATION_ESP8266_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/GUIDE_INTEGRATION_ESP8266_MQTT.md) et audit [AUDIT_FINAL_CONFORMITE_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FINAL_CONFORMITE_MQTT.md)).

En revanche, l'application reste **en cours d'achèvement sur le plan opérationnel, matériel et hébergement** :
- Le matériel **ESP8266 + DHT11** et son firmware client ne sont pas disponibles/réalisés.
- Le déploiement **PythonAnywhere en HTTPS** (`DEBUG = False`, `ALLOWED_HOSTS`, `DJANGO_SECRET_KEY`, `STATIC_ROOT`, TLS) n'est pas encore effectué.
- La configuration réelle des destinataires Telegram par rôle dans `.env`, la tâche planifiée d'escalade `check_incident_escalations`, la sécurisation réseau de Mosquitto hors laboratoire local, la tolérance de gigue temporelle IA C1 et la vérification réelle du téléchargement PNG restent à finaliser.

### Bilan synthétique (`16` exigences évaluées)

| Statut | Nombre | Exigences concernées |
| --- | --- | --- |
| **COMPLET** (`1.0`) | `10` / `16` | `1`, `2`, `3`, `4`, `5`, `7`, `8`, `9`, `10`, `11` |
| **PARTIEL** (`0.5`) | `4` / `16` | `6`, `12`, `13`, `14` |
| **NON RÉALISÉ** (`0.0`) | `2` / `16` | `15`, `16` |
| **Conformité globale calculée** | **`75.0 %`** | `(10 × 1.0 + 4 × 0.5 + 2 × 0.0) / 16 = 12.0 / 16` |

---

## 2. Tableau de conformité détaillé (`16` exigences)

| N° | Exigence vérifiée | Statut | Synthèse factuelle (implémentation vs vérification réelle) |
| --- | --- | --- | --- |
| 1 | Backend Django et API REST | **COMPLET** | `Django 6.1.3` + `DRF 3.18.3`, `12` routes dans [DHT/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/urls.py) ; vérifié par `manage.py check`, `75/75` tests et réponses HTTP en navigateur. |
| 2 | Base de données et intégrité des migrations | **COMPLET** | `4` migrations (`0001`–`0004`) toutes appliquées (`[X]`), `makemigrations --check --dry-run` sans dérive, [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) intacte (`2` mesures historiques préservées). |
| 3 | Gestion des réfrigérateurs et capteurs | **COMPLET** | `Refrigerator` (`min_temp < max_temp`, défaut `2.0–8.0 °C`) et `Sensor` (`device_uid`, `is_active`, `last_seen_at`) en base (`FRIGO-01`, `esp8266-001`) ; validé par tests unitaires et Admin. |
| 4 | Enregistrement des mesures | **COMPLET** | Modèle `Measurement` (alias `Dht11`) + `ingest_measurement()` partagée entre `POST /post/` et MQTT, `last_seen_at` atomique, `MEASUREMENT_INTERVAL_MINUTES = 20` ; vérifié par tests API, tests unitaires et test Mosquitto isolé. |
| 5 | Règles de création, mise à jour et fermeture des incidents | **COMPLET** | Un seul incident `OPEN` par réfrigérateur (`unique_open_incident_per_refrigerator`), `LOW_TEMP`/`HIGH_TEMP`, min/max/compteur, clôture automatique + durée ; vérifié par `11` tests (`IncidentManagementTests`), navigateur isolé et Mosquitto isolé. |
| 6 | Hiérarchie des notifications et ACK | **PARTIEL** | Moteur complet et mock-testé (`0 s` Technicien, `1 h` Manager, `2 h` CEO, continuité après ACK, résolution, `check_incident_escalations`) ; `3` utilisateurs de rôles ont un email en base, **mais** aucune variable `EMAIL_*` / `TELEGRAM_*_CHAT_ID` n'est renseignée dans `.env`, aucune tâche planifiée Windows n'est encore activée et aucun envoi réel multi-rôles n'a été testé hors mocks. |
| 7 | Gestion des utilisateurs et rôles | **COMPLET** | Auth session (`/api/auth/login|logout|me/`), parité fonctionnelle complète entre `TECHNICIAN`, `MANAGER` et `CEO` (`UsersAndGroupsParityTests`) ; `4` utilisateurs actifs (`1` superutilisateur + `3` opérateurs dans les `3` groupes) présents dans [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3). |
| 8 | Django Admin | **COMPLET** | `7` modèles enregistrés dans [DHT/admin.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/admin.py) (`5` journaux strictement lecture seule, `2` inlines lecture seule, validation `min_temp < max_temp`) ; vérifié par `DjangoAdminConfigurationTests` (`5` tests) + présence d'un superutilisateur actif en base. |
| 9 | Dashboard et indicateurs | **COMPLET** | Interface responsive ([dashboard.html](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/templates/DHT/dashboard.html), [dashboard.css](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/css/dashboard.css), [dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js)), `4` cartes KPI, incident actif avec durée dynamique ; vérifié par API et navigateur (`0` erreur JS). |
| 10 | Graphiques et historique des mesures | **COMPLET** | `2` graphiques `ECharts 5.5.1` (température avec bornes `2–8 °C`, humidité), zoom, sélecteur `1h`/`24h`/`7d`/`30d`/`all`, tableau historique paginé (`/api/measurements/`) ; vérifié par API et navigateur. |
| 11 | Actions opérateur : ACK, commentaires et archivage | **COMPLET** | Modèles `Acknowledgment` / `Comment`, endpoints `/api/incidents/<id>/{ack,comment,archive}/` protégés par session + CSRF, refus d'archivage si `OPEN`, UI modale et historique ; vérifié par tests API et navigateur isolé (`201 Created`). |
| 12 | Export CSV et PNG | **PARTIEL** | Export CSV (`/api/measurements/export/csv/`, BOM UTF-8, protection formules CSV) **vérifié** par test automatisé ; export PNG (`exportChartPng()` via `chartInstance.getDataURL`) **implémenté en JS** mais non vérifié par un test de téléchargement réel. |
| 13 | Prédiction IA à +15 minutes | **PARTIEL** | Pipeline C1 multi-fréquences (`1`, `5`, `10`, `20` min) et artefact [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) intégrés à `/api/dashboard/` et testés (`9` tests + navigateur) ; **limites** : aucune tolérance de gigue temporelle pour trames ESP8266 réelles, pas de seuil d'obsolescence, pas d'évaluation sur série réelle continue. |
| 14 | MQTT / Mosquitto | **PARTIEL** | Volet logiciel **complet** (`paho-mqtt==2.2.0`, `coldchain/measurements`, `QoS 0`, validation JSON stricte, `ingest_measurement()` partagée, `run_mqtt_subscriber`, `15` tests mockés, test local Mosquitto sur base isolée) ; **reste** la sécurisation du broker (`0.0.0.0:1883`, `allow_anonymous true`) hors labo local et le raccordement d'un émetteur matériel réel. |
| 15 | Intégration ESP8266 / DHT11 | **NON RÉALISÉ** | Matériel absent et non connecté ; aucun firmware `.ino` ni client Wi-Fi/DHT11/HTTPS écrit. Seuls les points d'entrée backend (`POST /post/` et MQTT) et la documentation ([AUDIT_PREPARATION_ESP8266.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_PREPARATION_ESP8266.md), [GUIDE_INTEGRATION_ESP8266_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/GUIDE_INTEGRATION_ESP8266_MQTT.md)) existent. |
| 16 | Déploiement PythonAnywhere et HTTPS | **NON RÉALISÉ** | [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py) toujours en développement (`DEBUG = True`, `ALLOWED_HOSTS = ['*']`, sans `STATIC_ROOT`, sans `CSRF_TRUSTED_ORIGINS`), `DJANGO_SECRET_KEY` absente de `.env`, aucun déploiement PythonAnywhere réalisé. |

---

## 3. Preuves techniques observées par exigence

- **Exigences 1 à 4 (Backend REST, Migrations, Réfrigérateurs/Capteurs, Mesures) :**
  - Routes dans [DHT/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/urls.py) (`/`, `/dashboard/`, `/list/`, `/post/`, `/api/auth/{login,logout,me}/`, `/api/dashboard/`, `/api/measurements/`, `/api/measurements/export/csv/`, `/api/incidents/`, `/api/incidents/<int:pk>/{ack,comment,archive}/`).
  - Modèles et contraintes SQL dans [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py) ; migrations `0001` à `0004` marquées `[X]` dans `manage.py showmigrations DHT`.
  - Ingestion unique factorisée dans `ingest_measurement()` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L179-L228)), appelée par `Dhtviews.perform_create()` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L187-L204)) et par `process_mqtt_message()` ([DHT/mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/mqtt_subscriber.py#L24-L55)).
- **Exigence 5 (Incidents) :**
  - `process_measurement_incident_with_status()` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L36-L103)) et contraintes `unique_open_incident_per_refrigerator` / dates dans [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py).
- **Exigence 6 (Notifications et ACK) :**
  - `ESCALATION_RULES` (`0`, `3600`, `7200 s`), `get_email_recipients()`, `get_telegram_recipients()`, `_deliver_notification()`, `_sanitize_error()` et `send_resolution_notifications()` dans [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py) ; commande [check_incident_escalations.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/check_incident_escalations.py).
  - État réel vérifié pendant cet audit : `.env` contient uniquement les `4` clés de base (`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`) sans les `6` variables de rôle (`EMAIL_*`, `TELEGRAM_*_CHAT_ID`) ; `Get-ScheduledTask` ne montre aucune tâche `ColdChain*` / `escalation` active sous Windows.
- **Exigences 7 et 8 (Utilisateurs, Rôles, Django Admin) :**
  - Contrôle SQLite en lecture seule sur [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) : `4` entrées `auth_user` actives (`1` superutilisateur + `3` opérateurs affectés respectivement aux groupes `TECHNICIAN`, `MANAGER` et `CEO`, chacun doté d'une adresse email valide ; présence d'un `4e` groupe `dev` en base).
  - [DHT/admin.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/admin.py) enregistre les `7` modèles avec `_ReadOnlyLogAdmin`, `AcknowledgmentInline`, `CommentInline` et `RefrigeratorAdminForm`.
- **Exigences 9, 10, 11 et 12 (Dashboard, Graphiques, Actions opérateur, Exports) :**
  - [DHT/views.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/views.py), [dashboard.html](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/templates/DHT/dashboard.html) (`echarts@5.5.1`), [dashboard.css](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/css/dashboard.css), [dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js#L653-L699) (`exportChartPng()`), `MeasurementExportCSVView` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py)).
- **Exigence 13 (Prédiction IA +15 min) :**
  - [DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py), [DHT/ml_train_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train_c1.py), [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py), artefact [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) (`1 867 705` octets) et paramètre `MEASUREMENT_INTERVAL_MINUTES = 20` ([projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L153)). *(Les anciens fichiers initiaux `rf_temp_15m.joblib`, `ml_features.py` et `ml_train.py` subsistent en parallèle.)*
- **Exigences 14, 15 et 16 (MQTT, ESP8266, PythonAnywhere/HTTPS) :**
  - [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt) (`paho-mqtt==2.2.0`), [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L28-L31) & [L157-L170](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L157-L170), [DHT/mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/mqtt_subscriber.py), [run_mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/run_mqtt_subscriber.py), [GUIDE_INTEGRATION_ESP8266_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/GUIDE_INTEGRATION_ESP8266_MQTT.md), [AUDIT_FINAL_CONFORMITE_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FINAL_CONFORMITE_MQTT.md), [AUDIT_PREPARATION_ESP8266.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_PREPARATION_ESP8266.md).
  - État Git vérifié : dernier commit `a66f2bc`, `54` entrées non commitées dans `git status -s` (travaux des tâches successives laissés en working tree sans commit/push conformément aux consignes) et dossier temporaire `.tmp_mqtt_test/` conservant la copie isolée de l'Étape 5 MQTT.

---

## 4. Tests et vérifications réellement exécutés

### A. Vérifications exécutées en direct dans cette session (en lecture seule)

1. **`.\.venv\Scripts\python.exe -m py_compile DHT\services.py DHT\api.py DHT\mqtt_subscriber.py DHT\management\commands\run_mqtt_subscriber.py projet\settings.py`** → `0` (succès).
2. **`.\.venv\Scripts\python.exe manage.py check`** → `System check identified no issues (0 silenced).`
3. **`.\.venv\Scripts\python.exe manage.py showmigrations DHT`** → `0001` à `0004` toutes cochées `[X]`.
4. **`.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run`** → `No changes detected`.
5. **`.\.venv\Scripts\python.exe manage.py test`** *(base de test temporaire Django, notifications et client MQTT mockés)* → **`Ran 75 tests in 64.447s — OK`** (`75/75` réussis, `0` échec, `0` ignoré), répartis dans :
   - `ColdChainNotificationTests` (`11`), `LegacyCompatibilityTests` (`5`), `IncidentManagementTests` (`11`), `DashboardReadAPITests` (`6`), `OperatorActionsAndAuthTests` (`6`), `DashboardFrontendAndSecurityTests` (`3`), `PredictionC1IntegrationTests` (`9`), `DjangoAdminConfigurationTests` (`5`), `UsersAndGroupsParityTests` (`4`), `MqttConfigurationStep1Tests` (`1`), `SharedIngestionServiceTests` (`3`), `MqttPayloadValidationStep3Tests` (`6`), `MqttSubscriberStep4Tests` (`5`).
6. **Contrôles directs base réelle & environnement :**
   - [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) : `SHA256` = `7FD7C6E979DF81306D9A0A57A4C3A8E65873FD1EE695E9349D942D736A0EDFB5`, `2` mesures historiques, `0` incident, `0` notification, `FRIGO-01`, `esp8266-001` (`last_seen_at = None`), `4` utilisateurs actifs (`1` superutilisateur + `3` opérateurs `TECHNICIAN`/`MANAGER`/`CEO`), `4` groupes.
   - `Get-ScheduledTask` : aucune tâche planifiée Windows enregistrée pour `check_incident_escalations`.
   - `.env` (noms de clés uniquement) : `4` clés présentes (`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`).

### B. Vérifications réalisées antérieurement et documentées dans le dépôt

- **Navigateur dashboard + IA C1 ([RAPPORT_VERIFICATION_DASHBOARD_IA.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/RAPPORT_VERIFICATION_DASHBOARD_IA.md)) :** vérification visuelle et fonctionnelle sur `http://127.0.0.1:8000` (base réelle, `prediction_15m = null` sur `dt ≈ 4.16 min`) et `http://127.0.0.1:8001` (copie isolée, `prediction_15m = 9.9272... °C` à `20 min`, ACK et commentaires `201 Created`, `0` erreur JS).
- **Test bout-en-bout MQTT local sur base isolée ([AUDIT_FINAL_CONFORMITE_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FINAL_CONFORMITE_MQTT.md)) :** `mosquitto_pub.exe → Mosquitto 127.0.0.1:1883 → run_mqtt_subscriber → db_isolated.sqlite3` (`4` messages : valide `5.2 °C`, JSON invalide, capteur inconnu, valide `9.8 °C` ouvrant l'incident `#1`, notifications neutralisées).

---

## 5. Limites identifiées

1. **Absence du matériel ESP8266 / DHT11 :** aucune mesure physique issue d'un capteur réel n'a transité ni par MQTT ni par REST HTTPS.
2. **Absence de configuration production/HTTPS :** `DEBUG = True`, `ALLOWED_HOSTS = ['*']`, `SECRET_KEY` de repli si `DJANGO_SECRET_KEY` absent, absence de `STATIC_ROOT` et d'hébergement PythonAnywhere.
3. **Alerting réel incomplet par rôle :** les `TELEGRAM_TECHNICIAN_CHAT_ID`, `TELEGRAM_MANAGER_CHAT_ID`, `TELEGRAM_CEO_CHAT_ID` (et fallbacks `EMAIL_*`) ne sont pas renseignés dans `.env`, aucune tâche planifiée n'exécute encore `check_incident_escalations`, et les envois Gmail/Telegram par rôle n'ont été testés qu'avec mocks. *(De plus, certains comptes gratuits PythonAnywhere restreignent les sorties SMTP Gmail.)*
4. **Gigue temporelle réelle vs IA C1 :** `ml_service.py` rejette (`prediction_15m = null`) tout pas différent de `{1, 5, 10, 20}` min exact et ne possède pas encore de seuil d'obsolescence (`stale`).
5. **Sécurité Mosquitto et API :** le broker Mosquitto local écoute sur `0.0.0.0:1883` avec `allow_anonymous true` sans TLS ; `POST /post/` reste sans jeton capteur.
6. **Vérification PNG manquante et traces locales :** téléchargement réel `.png` non vérifié en navigateur ; requête `/favicon.ico` en `404` bénin ; `54` fichiers non commités dans Git et dossier temporaire `.tmp_mqtt_test/` encore présent dans le workspace.

---

## 6. Ordre logique des tâches restantes

1. **Finaliser l'exploitation locale des notifications et vérifier l'export PNG :**
   - Renseigner dans `.env` les `CHAT_ID` Telegram (`TELEGRAM_TECHNICIAN_CHAT_ID`, `TELEGRAM_MANAGER_CHAT_ID`, `TELEGRAM_CEO_CHAT_ID`) et éventuels emails de repli (`EMAIL_*`) ;
   - Enregistrer et activer la tâche planifiée `check_incident_escalations` ;
   - Effectuer un essai réel contrôlé Gmail + Telegram par rôle, et vérifier le téléchargement PNG des graphiques ECharts en navigateur.
2. **Préparer l'environnement de déploiement HTTPS (PythonAnywhere) :**
   - Configurer `DEBUG = False`, `DJANGO_SECRET_KEY` dans `.env` serveur, `ALLOWED_HOSTS`, `STATIC_ROOT` + `collectstatic`, `CSRF_TRUSTED_ORIGINS` et HTTPS ;
   - Valider la connectivité sortante SMTP Gmail / API Telegram depuis PythonAnywhere et configurer la tâche périodique d'escalade sur l'hébergeur.
3. **Statuer sur la tolérance temporelle IA C1 (avant flux réel continu) :**
   - Décider si [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py) doit tolérer une gigue raisonnable autour de `{1, 5, 10, 20}` min et une durée maximale d'ancienneté avant le raccordement du capteur réel.
4. **Intégrer le matériel ESP8266 + DHT11 (dès disponibilité physique) :**
   - Durcir Mosquitto (pare-feu profil Privé, authentification/ACL ou TLS si utilisé en réseau réel) pour les essais MQTT LAN conformément à [GUIDE_INTEGRATION_ESP8266_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/GUIDE_INTEGRATION_ESP8266_MQTT.md) ;
   - Développer le firmware ESP8266 + DHT11 (`20 minutes` par défaut, filtrage `NaN`) et le valider en LAN puis sur l'endpoint **HTTPS** `POST /post/` déployé.
5. **Nettoyage final du dépôt (avant livraison) :**
   - Supprimer `.tmp_mqtt_test/` après validation et figer l'état du projet par commit Git lorsque vous le déciderez.

---

## 7. Méthode de calcul du pourcentage de conformité

- **Grille de notation équipondérée sur les `16` exigences de `TASK 09` :**
  - `COMPLET` (implémenté **et** vérifié en code/tests/fonctionnement attendu dans le périmètre actuel) = `1.0`
  - `PARTIEL` (implémenté partiellement ou vérifié uniquement en local/sous mocks avec compléments explicites restants) = `0.5`
  - `NON RÉALISÉ` (absent ou uniquement documenté/préparé sans implémentation effective) = `0.0`
- **Calcul exact :**

$$\text{Conformité} = \frac{(10 \times 1.0) + (4 \times 0.5) + (2 \times 0.0)}{16} = \frac{12.0}{16} = 75.0\ \%$$

- **Interprétation :** **`75.0 %`** reflète fidèlement un socle applicatif Django/DRF/Admin/Dashboard/IA/MQTT logiciel largement achevé et testé (`75/75`), mais dont le déploiement **PythonAnywhere HTTPS**, l'intégration matérielle **ESP8266/DHT11**, l'exploitation réelle des notifications par rôle et certaines vérifications finales restent à finaliser.
