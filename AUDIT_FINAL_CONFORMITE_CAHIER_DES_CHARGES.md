# AUDIT_FINAL_CONFORMITE_CAHIER_DES_CHARGES — Audit global de conformité Cold Chain Monitoring

Audit global en lecture seule comparant l'état réel vérifié du projet (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`) aux **16 domaines d'exigences** du cahier des charges initial.

> **Méthode et intégrité :** aucune modification de fichier, aucune migration, aucun réentraînement, aucune modification de [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) ou du CSV, aucun commit/push. Chaque statut repose exclusivement sur les fichiers, bases, commandes et exécutions observés dans le dépôt.

---

## 1. Matrice globale de conformité (16 domaines)

| N° | Domaine du cahier des charges | Composants / fichiers réels | Statut | Score |
| --- | --- | --- | --- | --- |
| 1 | Gestion des réfrigérateurs et des capteurs | [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py), migrations `0002`–`0004`, [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py), [DHT/serializers.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/serializers.py) | **TERMINÉ** | `1.0` |
| 2 | Acquisition et enregistrement des mesures (backend) | `Measurement`, `DHT11serialize`, `Dhtviews.perform_create()`, `MEASUREMENT_INTERVAL_MINUTES` | **TERMINÉ** | `1.0` |
| 3 | API Django REST | [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py), [DHT/serializers.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/serializers.py), [DHT/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/urls.py) | **TERMINÉ** | `1.0` |
| 4 | Gestion automatique des incidents | `Incident`, [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py), `Dhtviews.perform_create()` | **TERMINÉ** | `1.0` |
| 5 | Hiérarchie notifications Technicien / Manager / CEO | [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py), [check_incident_escalations.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/check_incident_escalations.py) | **PARTIELLEMENT TERMINÉ** | `0.5` |
| 6 | Notifications Gmail et Telegram | [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py), [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py), `.env` | **PARTIELLEMENT TERMINÉ** *(À VÉRIFIER en réel par rôle)* | `0.5` |
| 7 | Authentification et gestion des utilisateurs | `LoginAPIView`, `LogoutAPIView`, `CurrentUserAPIView`, `_resolve_user_role`, modale UI | **PARTIELLEMENT TERMINÉ** | `0.5` |
| 8 | ACK et commentaires des opérateurs | `Acknowledgment`, `Comment`, `IncidentAckAPIView`, `IncidentCommentAPIView`, UI | **TERMINÉ** | `1.0` |
| 9 | Dashboard HTML/CSS/JavaScript avec ECharts | [DHT/views.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/views.py), [dashboard.html](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/templates/DHT/dashboard.html), [dashboard.css](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/css/dashboard.css), [dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js) | **TERMINÉ** | `1.0` |
| 10 | Historique et archivage des incidents | `IncidentListAPIView`, `IncidentArchiveAPIView`, UI historique/détails | **TERMINÉ** | `1.0` |
| 11 | Export CSV et PNG | `MeasurementExportCSVView` (`/api/measurements/export/csv/`), `exportChartPng()` | **PARTIELLEMENT TERMINÉ** *(PNG À VÉRIFIER)* | `0.5` |
| 12 | Administration Django | [DHT/admin.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/admin.py) | **PARTIELLEMENT TERMINÉ** | `0.5` |
| 13 | Modèle IA RandomForest et prédiction +15 min | [DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py), [DHT/ml_train_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train_c1.py), [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py), [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) | **PARTIELLEMENT TERMINÉ** | `0.5` |
| 14 | Communication ESP8266, DHT11, Wi-Fi et HTTPS REST | Aucun fichier `.ino` ni configuration HTTPS capteur | **NON RÉALISÉ** | `0.0` |
| 15 | Prototype MQTT avec Mosquitto | Aucun script MQTT ; `paho-mqtt` absent de [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt) | **NON RÉALISÉ** | `0.0` |
| 16 | Déploiement PythonAnywhere | [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py) en mode dev local uniquement | **NON RÉALISÉ** | `0.0` |

---

## 2. Analyse détaillée et preuves par exigence

### 1. Gestion des réfrigérateurs et des capteurs — **TERMINÉ**
- **Exigence :** modéliser plusieurs réfrigérateurs avec seuils configurables (2–8 °C initiaux) et leurs capteurs DHT11 associés.
- **Preuves :** `Refrigerator` (contrainte `check_refrigerator_min_lt_max`, défauts `2.0` / `8.0`) et `Sensor` (`device_uid` unique, `is_active`, `last_seen_at`) dans [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py#L13-L49) ; migrations `0002`–`0004` appliquées (`db.sqlite3` : `DHT_refrigerator = 1`, `DHT_sensor = 1`) ; validation capteur/réfrigérateur actif dans `Dhtviews` et sélection par réfrigérateur dans `DashboardAPIView` ; tests `LegacyCompatibilityTests` et `IncidentManagementTests`.

### 2. Acquisition et enregistrement des mesures — **TERMINÉ** *(volet backend)*
- **Exigence :** enregistrer température, humidité et horodatage reçus des capteurs tout en conservant la compatibilité `/post/` et l'historique existant.
- **Preuves :** modèle `Measurement` (alias `Dht11 = Measurement`, index `idx_meas_fridge_recorded`), `DHT11serialize`, `Dhtviews.perform_create()` mettant à jour `Sensor.last_seen_at` de façon atomique, `MEASUREMENT_INTERVAL_MINUTES = 20` dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L153) ; `2` mesures historiques conservées dans `db.sqlite3` ; tests `LegacyCompatibilityTests` (`51/51 OK`). *(La collecte matérielle ESP8266 fait l'objet du point 14.)*

### 3. API Django REST — **TERMINÉ**
- **Exigence :** exposer des endpoints REST DRF pour l'ingestion, la lecture, le dashboard, les incidents, l'authentification et l'export.
- **Preuves :** `12` routes déclarées dans [DHT/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/urls.py) (`/list/`, `/post/`, `/api/auth/{login,logout,me}/`, `/api/dashboard/`, `/api/measurements/`, `/api/measurements/export/csv/`, `/api/incidents/`, `/api/incidents/<id>/{ack,comment,archive}/`) ; `manage.py check` sans erreur, `51/51` tests dans [DHT/tests.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py) et réponses HTTP `200`/`201` vérifiées en navigateur.

### 4. Gestion automatique des incidents — **TERMINÉ**
- **Exigence :** surveillance `2`–`8 °C`, détection `LOW_TEMP`/`HIGH_TEMP`, contrainte stricte d'un seul incident `OPEN` par réfrigérateur, suivi min/max/compteur, clôture automatique avec calcul de durée, conservation de l'historique.
- **Preuves :** contrainte `unique_open_incident_per_refrigerator` et `CheckConstraint` de dates/durées dans [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py#L140-L185) ; logique atomique dans [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py) ; validé par `IncidentManagementTests` (incluant gestion concurrente `IntegrityError`).

### 5. Hiérarchie des notifications Technicien, Manager et CEO — **PARTIELLEMENT TERMINÉ**
- **Exigence :** escalade hiérarchique Technicien (`0 s`), Manager (`1 h`), CEO (`2 h`), indépendante de l'ACK, vérifiable même sans nouvelles mesures, avec notification de résolution.
- **Preuves :** `ESCALATION_RULES` (`0`, `3600`, `7200 s`), `ensure_role_groups()`, résolution groupes + fallback `.env`, idempotence (`unique_pending_notification_per_event`, `unique_sent_notification_per_event`) dans [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py) ; commande [check_incident_escalations.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/check_incident_escalations.py) ; validé par `ColdChainNotificationTests` avec mocks.
- **Ce qui manque :** dans `.env`, les `6` variables de routage par rôle (`EMAIL_TECHNICIAN/MANAGER/CEO`, `TELEGRAM_TECHNICIAN/MANAGER/CEO_CHAT_ID`) ne sont pas renseignées ; dans `db.sqlite3`, `auth_group = 0` et `auth_user = 0` ; la tâche périodique (`cron` / planificateur) appelant `check_incident_escalations` n'est pas configurée sur serveur.

### 6. Notifications Gmail et Telegram — **PARTIELLEMENT TERMINÉ** *(À VÉRIFIER en réel par rôle)*
- **Exigence :** envoi par Gmail SMTP et bot Telegram, traçabilité des tentatives (`PENDING`/`SENT`/`FAILED`), non-blocage de l'ingestion, protection des secrets.
- **Preuves :** `MAILERS` (SMTP Gmail port `587` TLS) et variables Telegram dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L130-L150) ; `_deliver_notification()` et `_sanitize_error()` dans [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py) ; `.env` contient `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID` ; validé sous mocks dans `ColdChainNotificationTests`.
- **Ce qui manque / à vérifier :** aucun test réel sans mock n'a encore validé les notifications multi-rôles d'incidents (les tests unitaires utilisent `@patch` sur `send_mail` et `TeleBot`).

### 7. Authentification et gestion des utilisateurs — **PARTIELLEMENT TERMINÉ**
- **Exigence :** authentification opérateur par session Django pour tracer ACK, commentaires et archivage selon les groupes `TECHNICIAN`, `MANAGER`, `CEO`.
- **Preuves :** `LoginAPIView`, `LogoutAPIView`, `CurrentUserAPIView`, `_resolve_user_role` dans [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L421-L470) ; protection `IsAuthenticated` + CSRF sur ACK/commentaire/archivage ; testé dans `OperatorActionsAndAuthTests`, `DashboardFrontendAndSecurityTests` et navigateur isolé.
- **Ce qui manque :** la base réelle `db.sqlite3` contient actuellement `0` utilisateur (`auth_user = 0`) et `0` groupe (`auth_group = 0`) ; aucun rôle d'accès différencié (restriction de l'archivage à `MANAGER`/`CEO` non exigée mais à noter) et les endpoints `GET` / `POST /post/` restent non authentifiés en local.

### 8. ACK et commentaires des opérateurs — **TERMINÉ**
- **Exigence :** enregistrer plusieurs ACK et commentaires horodatés par utilisateur et rôle sans fermer l'incident ni bloquer l'escalade.
- **Preuves :** modèles `Acknowledgment` et `Comment` ; endpoints `POST /api/incidents/<id>/ack/` et `/comment/` ; formulaires et listes dans [dashboard.html](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/templates/DHT/dashboard.html) et [dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js) ; validés dans `DHT/tests.py` et en navigateur sur serveur isolé (`201 Created`).

### 9. Dashboard HTML/CSS/JavaScript avec ECharts — **TERMINÉ**
- **Exigence :** dashboard web responsive HTML/CSS/JS affichant température, humidité, état, incident actif avec durée dynamique, prédiction IA +15 min, sélection de période, zoom ECharts et historique.
- **Preuves :** [dashboard_view](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/views.py), [dashboard.html](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/templates/DHT/dashboard.html) (`echarts@5.5.1`), [dashboard.css](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/css/dashboard.css), [dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js) ; vérifié par `DashboardFrontendAndSecurityTests` et [RAPPORT_VERIFICATION_DASHBOARD_IA.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/RAPPORT_VERIFICATION_DASHBOARD_IA.md) (`0` erreur JS, rendu confirmé sur `http://127.0.0.1:8000` et `:8001`). *(Mineur : absence de `favicon.ico` générant un `404` navigateur inoffensif).*

### 10. Historique et archivage des incidents — **TERMINÉ**
- **Exigence :** consulter l'historique filtrable des incidents et archiver les incidents clôturés tout en conservant ACK, commentaires et durée.
- **Preuves :** `IncidentListAPIView` (`?status=...&refrigerator=...`), `IncidentArchiveAPIView` (refus sur `OPEN`, passage `CLOSED → ARCHIVED`), tableau et panneau détail dans le dashboard ; validé par `DHT/tests.py`.

### 11. Export CSV et PNG — **PARTIELLEMENT TERMINÉ** *(PNG À VÉRIFIER)*
- **Exigence :** exporter les données en CSV et les graphiques en PNG.
- **Preuves :** `MeasurementExportCSVView` (`/api/measurements/export/csv/`, BOM UTF-8, protection formules CSV, filtres) testé par `test_measurements_export_csv_format_and_filters` ; boutons `#export-png-temp-btn` / `#export-png-hum-btn` appelant `chartInstance.getDataURL({type: "png", ...})` dans [dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js#L653-L699).
- **À vérifier :** le téléchargement effectif d'un fichier `.png` via clic navigateur n'a pas fait l'objet d'un test dédié (CSV testé côté API, PNG implémenté côté JS).

### 12. Administration Django — **PARTIELLEMENT TERMINÉ**
- **Exigence :** administrer les données et entités Cold Chain via `/admin/`.
- **Preuves :** [DHT/admin.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/admin.py) enregistre uniquement `Dht11` (`Measurement`).
- **Ce qui manque :** `Refrigerator`, `Sensor`, `Incident`, `Acknowledgment`, `Comment` et `Notification` ne sont pas enregistrés dans `DHT/admin.py`, et aucun superutilisateur n'existe actuellement dans `db.sqlite3` (`auth_user = 0`).

### 13. Modèle IA RandomForest et prédiction à +15 minutes — **PARTIELLEMENT TERMINÉ**
- **Exigence :** modèle Random Forest (Python, Pandas, Scikit-learn) entraîné sur le dataset synthétique `43 200` lignes, adapté aux données réelles et à une fréquence par défaut de `20 minutes`, intégré dans le dashboard.
- **Preuves :** pipeline multi-fréquences C1 (`1`, `5`, `10`, `20` min) sans interpolation dans [DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py) et [DHT/ml_train_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train_c1.py) ; artefact [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) audité dans [AUDIT_FINAL_IA_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FINAL_IA_C1.md) (`MAE Test 20 min = 0.3615 °C`, `-50.38 %` vs persistance) ; service [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py) branché sur `DashboardAPIView` ; `9` tests unitaires/API dans `DHT/tests.py` + vérification navigateur dans [RAPPORT_VERIFICATION_DASHBOARD_IA.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/RAPPORT_VERIFICATION_DASHBOARD_IA.md).
- **Ce qui manque / limites :** sans tolérance autour des fréquences exactes `{1, 5, 10, 20}` min ni seuil d'obsolescence validé, toute gigue réseau réelle côté ESP8266 fera retourner `None`, et le modèle n'a pas encore été évalué sur un flux continu de mesures réelles DHT11 (données actuelles en base : `2` points à `dt ≈ 4.16 min`). *(L'ancien artefact `rf_temp_15m.joblib` et les scripts initiaux `ml_features.py` / `ml_train.py` sont aussi conservés en parallèle.)*

### 14. Communication ESP8266, DHT11, Wi-Fi et HTTPS REST — **NON RÉALISÉ**
- **Constat vérifié :** aucun code Arduino/ESP8266 (`.ino`), aucune gestion matérielle DHT11/Wi-Fi ni client **HTTPS** dans le dépôt (seul l'endpoint HTTP Django `POST /post/` existe côté serveur).

### 15. Prototype MQTT avec Mosquitto — **NON RÉALISÉ**
- **Constat vérifié :** aucun client/subscriber/publisher MQTT dans le projet, aucune configuration Mosquitto, `paho-mqtt` absent de [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt) et de `.venv`.

### 16. Déploiement PythonAnywhere — **NON RÉALISÉ**
- **Constat vérifié :** [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py) reste en configuration de développement (`DEBUG = True`, `ALLOWED_HOSTS = ['*']`, pas de `STATIC_ROOT`, pas de réglages HTTPS/`CSRF_TRUSTED_ORIGINS`), `DJANGO_SECRET_KEY` absent du `.env` local, et aucun déploiement PythonAnywhere effectué.

---

## 3. Éléments restant à réaliser

1. **Matériel & Firmware ESP8266 (domaine 14) :** écrire et téléverser le programme ESP8266 + DHT11 (Wi-Fi, fréquence configurable `20 min` par défaut, envoi HTTPS REST vers `/post/`).
2. **Prototype MQTT (domaine 15) :** ajouter `paho-mqtt`, configurer le broker Mosquitto et implémenter le subscriber/publisher MQTT prévu au cahier des charges.
3. **Déploiement PythonAnywhere (domaine 16) :** configurer `DEBUG=False`, `ALLOWED_HOSTS`, `DJANGO_SECRET_KEY`, `STATIC_ROOT` (`collectstatic`), `CSRF_TRUSTED_ORIGINS`/HTTPS, `.env` serveur, et valider la disponibilité des sorties SMTP Gmail / API Telegram sur PythonAnywhere.
4. **Configuration & Exploitation locale (domaines 5, 6, 7, 12) :** créer les utilisateurs, groupes (`TECHNICIAN`, `MANAGER`, `CEO`) et un superutilisateur ; compléter `.env` (`EMAIL_*`, `TELEGRAM_*_CHAT_ID`) ; enregistrer les `6` nouveaux modèles dans `DHT/admin.py` ; planifier `manage.py check_incident_escalations` (cron) et tester un envoi réel Gmail/Telegram par rôle.
5. **Finalisation vérifications / tolérance IA (domaines 11, 13) :** valider le téléchargement PNG réel en navigateur ; décider si une tolérance temporelle autour de `{1, 5, 10, 20}` min et un seuil d'obsolescence doivent être ajoutés pour tolérer la gigue réseau de l'ESP8266 ; évaluer le modèle sur de vraies mesures collectées.

---

## 4. Risques et blocages identifiés

1. **Gigue d'horodatage ESP8266 vs règle exacte de `ml_service.py` :** `Measurement.recorded_at` étant généré côté serveur (`auto_now_add=True`), un envoi à `20 min ± 2 s` donnera `dt_minutes ≠ 20.0` et forcera `prediction_15m = null` tant qu'aucune tolérance explicite n'aura été validée.
2. **Absence de seuil d'obsolescence IA :** si un capteur s'arrête exactement après deux mesures espacées de `20 min`, la dernière prédiction resterait affichée indéfiniment sans règle d'ancienneté maximale.
3. **Restrictions réseau PythonAnywhere (compte gratuit) :** certains comptes gratuits bloquent les connexions SMTP sortantes (`smtp.gmail.com:587`) ou limitent les domaines autorisés ; point à vérifier avant la mise en production des alertes Gmail/Telegram.
4. **Sécurité de développement active :** `DEBUG = True`, `ALLOWED_HOSTS = ['*']`, `SECRET_KEY` de secours si `DJANGO_SECRET_KEY` est omise, et `POST /post/` sans authentification/jeton capteur.
5. **Données synthétiques IA :** absence de points `< 2 °C` et absence des variables physiques `Door_Status`/`Ambient_Temp`/`Compressor`/`Power_Status` (prédiction indicative uniquement).

---

## 5. Bilan global et pourcentage de conformité

| Catégorie | Nombre de domaines | Détail |
| --- | --- | --- |
| **TERMINÉ** (`1.0`) | `7` / `16` | Domaines `1`, `2`, `3`, `4`, `8`, `9`, `10` |
| **PARTIELLEMENT TERMINÉ** (`0.5`) | `6` / `16` | Domaines `5`, `6`, `7`, `11`, `12`, `13` |
| **NON RÉALISÉ** (`0.0`) | `3` / `16` | Domaines `14`, `15`, `16` |

### Pourcentage global de conformité justifié : **`62.5 %`**

$$\frac{(7 \times 1.0) + (6 \times 0.5) + (3 \times 0.0)}{16} = \frac{10.0}{16} = 62.5\ \%$$

- **Justification :** le cœur applicatif Django REST, la modélisation multi-réfrigérateurs, la gestion automatique des incidents, le dashboard ECharts, le workflow ACK/commentaires/archivage et l'intégration du modèle IA C1 sont implémentés et vérifiés (`51/51` tests automatisés + vérification navigateur). En revanche, l'absence complète des volets **ESP8266/HTTPS** (`0 %`), **MQTT/Mosquitto** (`0 %`) et **PythonAnywhere** (`0 %`), ainsi que les compléments d'exploitation (`.env` par rôle, utilisateurs/admin, vérification PNG réelle, tolérance gigue IA), placent objectivement l'avancement global à **`62.5 %`**.
