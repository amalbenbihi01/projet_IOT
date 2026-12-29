# AUDIT_FINAL_GLOBAL_APRES_TESTS — Audit final global après les 6 phases de test

Audit technique global en lecture seule évaluant l'état réel du projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`) après l'exécution des **6 phases** de test du cycle complet incidents et notifications sur base isolée.

> **Rappel documentaire :** aucun fichier source du cahier des charges initial (`PDF`/`DOCX`) n'est présent dans le dépôt ; les exigences de référence proviennent des spécifications documentées dans le projet ([AUDIT_FINAL_CONFORMITE_CAHIER_DES_CHARGES.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FINAL_CONFORMITE_CAHIER_DES_CHARGES.md), [AUDIT_GLOBAL_FINAL_COLD_CHAIN.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_GLOBAL_FINAL_COLD_CHAIN.md), [README.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/README.md)) et de la demande d'audit, sans exigence ajoutée.

> **Contraintes strictes respectées :** audit en lecture seule (`mode=ro` pour SQLite), aucun fichier existant modifié, `.env` inchangé, [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) et [db_isolated.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.tmp_incident_test/db_isolated.sqlite3) non modifiées, aucune mesure/incident/notification créé, aucun email/Telegram envoyé, aucune tâche planifiée modifiée, aucun secret affiché, aucun commit/push.

---

## 1. Résumé exécutif

Les **6 phases de test** du cycle incidents et notifications ont validé de bout en bout, sur copie isolée ([db_isolated.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.tmp_incident_test/db_isolated.sqlite3)), le comportement complet de la chaîne logicielle Cold Chain :
- ouverture automatique d'un incident `HIGH_TEMP` sur mesure hors plage (`10.5 °C`), alerte **N1 Technicien** immédiate ;
- acquittement (**ACK**) par un utilisateur du groupe `TECHNICIAN` maintenant l'incident `OPEN` ;
- poursuite des escalades **N2 Manager** (`+65 min`) et **N3 CEO** (`+125 min`) via la commande réelle `manage.py check_incident_escalations`, malgré l'ACK ;
- idempotence stricte (`0` doublon lors d'une seconde exécution immédiate) ;
- clôture automatique au retour à la normale (`5.0 °C`), calcul exact de `duration_seconds` (`7575 s`) et envoi des notifications de résolution avec déduplication par `(canal, destinataire)`.

Sur les **10 notifications** produites dans la base isolée, les **6** notifications `EMAIL` ont été simulées (`mock` `send_mail`, statut `SENT`) et les **4** notifications `TELEGRAM` ont été **réellement envoyées et confirmées `SENT`** vers le Chat ID privé de test `9117309334`. La base réelle [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) est demeurée strictement intacte.

À ce stade, le **cœur logiciel applicatif** (Django REST, incidents, ACK/escalade/résolution, utilisateurs/groupes, Django Admin, dashboard ECharts, prototype logiciel MQTT, intégration IA C1) est **opérationnel et vérifié localement**. Les principaux écarts restant avant mise en production concernent :
1. l'envoi **Gmail SMTP réel** (non testé hors mocks) et la différenciation des `CHAT_ID` Telegram par rôle réel ;
2. le mode `Interactive` de la tâche Windows `ColdChain_Incident_Escalations` (liée à une session utilisateur ouverte sur un PC allumé) ;
3. les réglages de sécurité production (`DEBUG=True`, `ALLOWED_HOSTS=['*']`, `DJANGO_SECRET_KEY`, sécurisation de Mosquitto hors labo) ;
4. le matériel **ESP8266 + DHT11** (non disponible), son firmware, le test réel du téléchargement PNG et le déploiement **PythonAnywhere HTTPS**.

---

## 2. Résultats vérifiés des 6 phases (contrôle en lecture seule sur les bases)

L'inspection directe en lecture seule (`sqlite3` URI `?mode=ro`) de [db_isolated.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.tmp_incident_test/db_isolated.sqlite3) et de [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) confirme les éléments suivants :

| Phase | Action exécutée | Preuves vérifiées en base isolée & rapports |
| --- | --- | --- |
| **Phase 1** | Préparation et redirection isolée | Copie créée sous `.tmp_incident_test/db_isolated.sqlite3` avec même `SHA256` initial que `db.sqlite3` (`7FD7C6E979DF81306D9A0A57A4C3A8E65873FD1EE695E9349D942D736A0EDFB5`) ; redirection Django vérifiée (`2` mesures, `0` incident, `0` notification au départ). |
| **Phase 2** | Mesure anomalie `POST /post/` (`10.5 °C`, `55.0 %`, `esp8266-001`) | `HTTP 201` ; mesure `id=3` enregistrée (`DHT_measurement`: `3` lignes) ; `Incident #1` créé (`OPEN`, `HIGH_TEMP`, `trigger_temp=10.5`, `min=10.5`, `max=10.5`, `out_of_range_count=1`, `escalation_level=1`) ; N1 `EMAIL` mocké `SENT` + N1 `TELEGRAM` réel `SENT` (`9117309334`). |
| **Phase 3** | Acquittement `POST /api/incidents/1/ack/` (`user_id=4`, groupe `TECHNICIAN`) | `HTTP 201` ; `DHT_acknowledgment`: `1` ligne (`id=1`, `incident_id=1`, `user_id=4`, `role_at_ack='TECHNICIAN'`, `note='Pris en charge test isolé'`) ; `Incident #1` resté `OPEN`, `is_acknowledged=1`, `escalation_level=1`, `0` nouvelle notification. |
| **Phase 4** | Escalade N2 Manager (`opened_at` reculé de `65 min`, `check_incident_escalations`) | `Incident #1` resté `OPEN` et `is_acknowledged=1`, passé à `escalation_level=2` ; N2 `EMAIL` mocké `SENT` + N2 `TELEGRAM` réel `SENT` (`9117309334`) ; N1 inchangé (`0` doublon). |
| **Phase 5** | Escalade N3 CEO (`opened_at` reculé à `125 min`) + 2e exécution idempotente | `Incident #1` passé à `escalation_level=3` (`OPEN`, `is_acknowledged=1`) ; N3 `EMAIL` mocké `SENT` + N3 `TELEGRAM` réel `SENT` (`9117309334`) ; 2e exécution immédiate : `notifications envoyées=0`, total resté à `6` (`0` doublon). |
| **Phase 6** | Retour à la normale `POST /post/` (`5.0 °C`, `52.0 %`, `esp8266-001`) | `HTTP 201` ; mesure `id=4` enregistrée (`DHT_measurement`: `4` lignes) ; `Incident #1` seul incident (`CLOSED`, `duration_seconds=7575`, `is_acknowledged=1`, `escalation_level=3`) ; `4` notifications `RESOLUTION` `SENT` (`3 EMAIL` mockés + `1 TELEGRAM` réel dédupliqué sur `9117309334`). |

### Récapitulatif vérifié de `DHT_notification` dans `.tmp_incident_test/db_isolated.sqlite3` (`10` lignes, `100 % SENT`)

- **Alertes (`ALERT`, `6` lignes) :** `N1 TECHNICIAN` (`1 EMAIL` + `1 TELEGRAM`), `N2 MANAGER` (`1 EMAIL` + `1 TELEGRAM`), `N3 CEO` (`1 EMAIL` + `1 TELEGRAM`).
- **Résolutions (`RESOLUTION`, `4` lignes) :** `3 EMAIL` (`TECHNICIAN`, `MANAGER`, `CEO`) + **`1 TELEGRAM`** (dédupliqué sur `(TELEGRAM, 9117309334)`).
- **Total :** `6 EMAIL` simulés (`mock`) + `4 TELEGRAM` réellement envoyés = **`10`** notifications tracées.
- **Intégrité de la base réelle [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) :** toujours **`2`** mesures, **`0`** incident, **`0`** notification ; `SHA256` inchangé (`7FD7C6E979DF81306D9A0A57A4C3A8E65873FD1EE695E9349D942D736A0EDFB5`).

---

## 3. Tableau de conformité détaillé

Statuts utilisés : `CONFORME`, `PARTIELLEMENT CONFORME`, `NON CONFORME`, `NON TESTÉ`.

### 3.1 Cycle incidents et notifications

| Élément vérifié | Statut | Preuves et justification concrète |
| --- | --- | --- |
| Ouverture automatique d'un incident sur anomalie | **CONFORME** | Vérifié en Phase 2 (`POST /post/` à `10.5 °C` > `8.0 °C` → `Incident #1 OPEN`, `HIGH_TEMP`), ainsi que pour `LOW_TEMP` et `HIGH_TEMP` dans `IncidentManagementTests` ([DHT/tests.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py#L578-L617)). |
| Une seule occurrence d'incident ouvert par réfrigérateur | **CONFORME** | Contrainte SQL `unique_open_incident_per_refrigerator` ([DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py#L168-L173)), gestion `IntegrityError` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L84-L102)), `Incident #1` unique sur Phases 2–6 et tests de concurrence (`DHT/tests.py`). |
| Enregistrement des températures minimales et maximales | **CONFORME** | `min_temp_observed` / `max_temp_observed` mis à jour atomiquement par `Least`/`Greatest` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L22-L33)) ; constaté en Phase 2 (`10.5`/`10.5` sur `1` anomalie) et prouvé sur anomalies multiples dans `IncidentManagementTests` (`test_consecutive_anomalies_update_single_open_incident`). |
| ACK par un technicien et maintien de l'incident ouvert | **CONFORME** | Phase 3 (`POST /api/incidents/1/ack/` par utilisateur actif groupe `TECHNICIAN`) : `HTTP 201`, `Acknowledgment` créé, `is_acknowledged=True`, `status='OPEN'` préservé ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L451-L483)). |
| Escalades N1 (immédiat), N2 (`1 h`), N3 (`2 h`) malgré ACK | **CONFORME** | `ESCALATION_RULES` (`0`, `3600`, `7200 s`) et absence de blocage sur `is_acknowledged` ([DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L17-L21), [L249-L251](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L249-L251)) ; démontré en Phases 2, 3, 4 (`+65 min`) et 5 (`+125 min`) avec Telegram réel. |
| Absence de doublons lors d'une seconde exécution | **CONFORME** | Contraintes `unique_pending_notification_per_event` et `unique_sent_notification_per_event` ([DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py#L294-L315)) ; Phase 5 (2e exécution : `notifications envoyées=0`) + `ColdChainNotificationTests`. |
| Fermeture automatique au retour à la normale et calcul de durée | **CONFORME** | Phase 6 (`5.0 °C`) : passage automatique à `CLOSED`, `duration_seconds=7575` exact (`closed_at - opened_at`), `is_acknowledged=1` et `escalation_level=3` conservés. |
| Notifications de résolution et déduplication des destinataires | **CONFORME** | `send_resolution_notifications()` ([DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L306-L352)) : Phase 6 produit `3 EMAIL` (mockés) + `1 TELEGRAM` dédupliqué sur `(TELEGRAM, 9117309334)` pour les destinataires `ALERT` `SENT`. |
| Gestion des échecs et tentatives de notification | **CONFORME** *(code & tests unitaires)* | `FAILED`, `PENDING` expirés (`300 s`), isolation `try/except`, masquage `_sanitize_error()` vérifiés dans `ColdChainNotificationTests` et [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L94-L220) *(aucun échec provoqué pendant les Phases 2–6)*. |
| Envoi Gmail SMTP réel (sans mock) | **NON TESTÉ** | `send_mail` volontairement mocké pendant les 6 phases et dans `DHT/tests.py` ; seul le chargement de `MAILERS['default']` (`smtp.gmail.com:587`, `use_tls=True`) est vérifié sans envoi. |

### 3.2 Configuration, automatisation et sécurité

| Élément vérifié | Statut | Preuves et justification concrète |
| --- | --- | --- |
| Configuration Gmail / Telegram et résolution des 3 rôles | **PARTIELLEMENT CONFORME** | `.env` contient `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `TELEGRAM_TOKEN`, `TELEGRAM_TECHNICIAN_CHAT_ID`, `TELEGRAM_MANAGER_CHAT_ID`, `TELEGRAM_CEO_CHAT_ID` ; `3` emails résolus via les utilisateurs actifs des groupes `TECHNICIAN`/`MANAGER`/`CEO`, `3` Chat ID résolus (`9117309334` partagé en test). **Limites :** fallbacks `EMAIL_TECHNICIAN/MANAGER/CEO` absents de `.env` ; en production il faudra `3` Chat ID distincts par personne/groupe. |
| Tâche planifiée Windows `ColdChain_Incident_Escalations` | **PARTIELLEMENT CONFORME** | Vérifié via `Get-ScheduledTask` : tâche présente, `State=Ready`, `Enabled=True`, `Interval=PT1M`, `MultipleInstances=IgnoreNew`, `LastRunTime=26/12/2026 18:17:59`, `LastTaskResult=0`. **Limite :** `LogonType=Interactive` (droits non admin) → ne s'exécute pas si le PC est éteint ou la session Windows fermée. |
| Protection des secrets `.env` | **CONFORME** | `.env` exclu par [`.gitignore`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.gitignore), jamais affiché ni commité, `_sanitize_error()` masque `TELEGRAM_TOKEN` et mot de passe SMTP ([DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L94-L110)). |
| Sécurité du broker MQTT | **PARTIELLEMENT CONFORME** | `C:\Program Files\mosquitto\mosquitto.conf` utilise `listener 1883 0.0.0.0` et `allow_anonymous true` sans TLS ni ACL : adapté uniquement au prototype local, **non conforme** pour un réseau ouvert/Internet. |
| Authentification, permissions API et paramètres de production | **PARTIELLEMENT CONFORME** | Actions opérateur (`/api/incidents/<id>/{ack,comment,archive}/`) protégées par `SessionAuthentication` + `IsAuthenticated` + CSRF ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L451-L552)). **Limites :** `POST /post/` et routes `GET` de lecture sont en `AllowAny` sans jeton capteur ; `projet/settings.py` est encore en mode dev (`DEBUG=True`, `ALLOWED_HOSTS=['*']`, `DJANGO_SECRET_KEY` absente de `.env`). |

### 3.3 Autres parties du cahier des charges

| Domaine | Statut | Preuves et justification concrète |
| --- | --- | --- |
| Gestion des réfrigérateurs, capteurs et Django Admin | **CONFORME** | Modèles `Refrigerator` / `Sensor` ([DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py)), migrations `0001`–`0004` appliquées, `7` modèles enregistrés dans [DHT/admin.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/admin.py) (`5` journaux lecture seule), superutilisateur + `FRIGO-01` + `esp8266-001` en base, `DjangoAdminConfigurationTests` (`5/5 OK`). |
| Gestion des utilisateurs et rôles (`TECHNICIAN`, `MANAGER`, `CEO`) | **CONFORME** | `4` utilisateurs actifs en base (`1` superutilisateur + `3` opérateurs dans les `3` groupes à permissions identiques `52/52`), parité fonctionnelle vérifiée (`UsersAndGroupsParityTests`). |
| API REST (`/list/`, `/post/`, `/api/*`) | **CONFORME** | `12` routes dans [DHT/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/urls.py), compatibilité historique préservée et délégation à `ingest_measurement()` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L187-L204)), tests API (`75/75 OK`) + Phases 2/3/6. |
| Dashboard, indicateurs et graphiques ECharts | **CONFORME** | [dashboard.html](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/templates/DHT/dashboard.html), [dashboard.css](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/css/dashboard.css), [dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js) (`echarts@5.5.1`), `4` cartes KPI, durée dynamique, filtres période ; vérifié en navigateur ([RAPPORT_VERIFICATION_DASHBOARD_IA.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/RAPPORT_VERIFICATION_DASHBOARD_IA.md), `0` erreur JS). |
| Historique et archivage des incidents | **CONFORME** | `IncidentListAPIView`, `IncidentArchiveAPIView` (refus sur `OPEN`, `CLOSED → ARCHIVED`), `Comment`, interface historique/détail ; vérifié par `OperatorActionsAndAuthTests` et navigateur isolé. |
| Export CSV et PNG | **PARTIELLEMENT CONFORME** | Export CSV (`/api/measurements/export/csv/`, BOM UTF-8, anti-injection formules) vérifié par test (`test_measurements_export_csv_format_and_filters`) ; export PNG (`exportChartPng()`) implémenté en JS mais **NON TESTÉ** par téléchargement réel en navigateur. |
| Prototype MQTT / Mosquitto | **PARTIELLEMENT CONFORME** | Couche logicielle Django complète et testée (`paho-mqtt==2.2.0`, `coldchain/measurements`, `QoS 0`, `run_mqtt_subscriber`, `15` tests mockés + test local `mosquitto_pub` sur base isolée documenté dans [AUDIT_FINAL_CONFORMITE_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FINAL_CONFORMITE_MQTT.md)) ; sécurité broker LAN et émetteur matériel restants. |
| Prédiction IA à +15 minutes (`C1`) | **PARTIELLEMENT CONFORME** | [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) intégré via [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py) dans `/api/dashboard/`, vérifié par `9` tests et navigateur (`null` à `4.16 min`, numérique à `20 min`) ; pas de tolérance de gigue temporelle ESP8266 ni de seuil d'obsolescence, ni d'évaluation sur série réelle continue. |
| Matériel ESP8266 / DHT11 (firmware & intégration physique) | **NON CONFORME / NON TESTÉ** | Matériel non connecté ; aucun firmware `.ino` écrit. Seule la documentation préparatoire ([AUDIT_PREPARATION_ESP8266.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_PREPARATION_ESP8266.md), [GUIDE_INTEGRATION_ESP8266_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/GUIDE_INTEGRATION_ESP8266_MQTT.md)) est en place. |
| Déploiement PythonAnywhere (HTTPS) | **NON CONFORME** | Aucun déploiement réalisé ; paramètres production (`DEBUG=False`, `DJANGO_SECRET_KEY`, `ALLOWED_HOSTS`, `STATIC_ROOT`, `CSRF_TRUSTED_ORIGINS`, cron PythonAnywhere) non configurés. |

---

## 4. Problèmes et risques identifiés

1. **Envoi Gmail SMTP réel non encore prouvé :** l'absence de test réel Gmail laisse un risque de blocage réseau/pare-feu ou de rejet d'authentification SMTP (en particulier lors du futur passage sur PythonAnywhere, où certains comptes gratuits bloquent `smtp.gmail.com:587`).
2. **Tâche planifiée Windows en mode `Interactive` :** sur le poste Windows actuel, `ColdChain_Incident_Escalations` cesse de tourner dès que la session utilisateur est fermée ou que le poste est éteint/en veille.
3. **Chat ID Telegram unique pour les 3 rôles en phase de test :** `9117309334` est configuré pour `TECHNICIAN`, `MANAGER` et `CEO` dans `.env` ; il faudra attribuer les Chat ID réels distincts du Manager et du CEO avant la mise en service.
4. **Configuration développement non durcie :** `DEBUG=True`, `ALLOWED_HOSTS=['*']`, `DJANGO_SECRET_KEY` absente de `.env`, `POST /post/` sans authentification capteur, et Mosquitto ouvert sur `0.0.0.0:1883` sans mot de passe ni TLS.
5. **Gigue d'horodatage ESP8266 vs règle stricte IA C1 :** en flux réel, un léger retard réseau autour de `20 min` produira `dt_minutes != 20.0` et fera afficher `prediction_15m = null` tant qu'une tolérance explicite n'est pas validée.
6. **État de travail du dépôt :** `git status` contient de nombreux fichiers non commités ainsi que deux dossiers temporaires de tests isolés (`.tmp_mqtt_test/` et `.tmp_incident_test/`).

---

## 5. Éléments restant à développer ou tester

1. **Tests de vérification logicielle complémentaires :**
   - Essai réel contrôlé d'envoi **Gmail SMTP** (hors mocks) sur copie isolée ;
   - Vérification réelle en navigateur du téléchargement **PNG** des deux graphiques ECharts (et ajout facultatif d'un `favicon.ico` si souhaité).
2. **Configuration d'exploitation locale / production :**
   - Renseigner dans `.env` les `3` Chat ID Telegram distincts (Technicien, Manager, CEO) et les `3` emails de repli (`EMAIL_TECHNICIAN`, `EMAIL_MANAGER`, `EMAIL_CEO`) ;
   - Configurer les paramètres production Django (`DEBUG=False`, `DJANGO_SECRET_KEY`, `ALLOWED_HOSTS`, `STATIC_ROOT`, `collectstatic`, `CSRF_TRUSTED_ORIGINS`).
3. **Intégration matérielle (dès réception de l'ESP8266 + DHT11) :**
   - Durcir Mosquitto (pare-feu profil Privé, authentification/ACL ou TLS) si testé en MQTT sur LAN ;
   - Écrire le firmware ESP8266 + DHT11 (`20 min` par défaut, filtrage `NaN`) et valider en réel l'acquisition MQTT locale puis l'acquisition **HTTPS REST** vers `POST /post/`.
4. **Déploiement PythonAnywhere :**
   - Mettre en ligne l'application WSGI en HTTPS, planifier `manage.py check_incident_escalations` via les tâches planifiées PythonAnywhere et vérifier SMTP/Telegram depuis le serveur.

---

## 6. Priorités recommandées avant déploiement

1. **Priorité 1 — Sécurisation Django & `.env` de production :** définir `DJANGO_SECRET_KEY`, passer `DEBUG=False`, restreindre `ALLOWED_HOSTS`, configurer `STATIC_ROOT` / `CSRF_TRUSTED_ORIGINS` / HTTPS, et compléter les destinataires réels dans `.env`.
2. **Priorité 2 — Validation réelle Gmail SMTP + export PNG :** exécuter un essai réel d'envoi Gmail (en copie isolée puis sur l'hébergement cible) et valider le téléchargement PNG en navigateur.
3. **Priorité 3 — Déploiement PythonAnywhere + tâche planifiée serveur :** configurer le WSGI HTTPS et la tâche périodique `check_incident_escalations` côté serveur (indépendante d'une session Windows ouverte).
4. **Priorité 4 — Intégration physique ESP8266 / DHT11 :** raccorder le matériel, écrire le firmware (`20 min`, sans `NaN`), durcir Mosquitto pour les essais MQTT LAN et valider la remontée HTTPS vers `/post/`, en statuant si besoin sur la tolérance temporelle IA C1.
5. **Priorité 5 — Propreté du dépôt :** supprimer `.tmp_mqtt_test/` et `.tmp_incident_test/` une fois les résultats archivés, puis commiter proprement les sources (sans `.env` ni bases temporaires).

---

## 7. Conclusion sur l'état réel du projet

**PROJET LOGICIELLEMENT ABOUTI ET VALIDÉ EN LOCAL — NON PRÊT POUR LA PRODUCTION MATÉRIELLE/HÉBERGÉE TANT QUE GMAIL RÉEL, ESP8266 ET PYTHONANYWHERE NE SONT PAS FINALISÉS.**

La totalité du cycle métier **acquisition → détection `2–8 °C` → ACK sans fermeture → escalades chronologiques N1/N2/N3 → idempotence → clôture automatique → notifications de résolution et déduplication** est **démontrée et prouvée** sur base isolée avec de vrais messages Telegram et `75/75` tests unitaires réussis. Le passage en production réelle requiert désormais principalement la validation SMTP Gmail hors mock, le déploiement HTTPS sur PythonAnywhere, la configuration des destinataires finaux et l'intégration du matériel ESP8266/DHT11 dès sa disponibilité.
