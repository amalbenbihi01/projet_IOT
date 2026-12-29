# AUDIT_FINAL_CONFORMITE_MQTT — Audit technique final de conformité MQTT

Audit strictement en lecture seule vérifiant la conformité de l'implémentation **MQTT / Mosquitto** (étapes 1 à 6) par rapport au cahier des charges initial et à [PLAN_IMPLEMENTATION_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/PLAN_IMPLEMENTATION_MQTT.md).

> **Périmètre et contraintes respectés :** aucun fichier applicatif modifié, aucune nouvelle dépendance installée, `.env` et [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) inchangées, aucune migration créée, artefact IA C1 intact, service Windows Mosquitto non modifié ni démarré pendant cet audit, aucun commit ni push Git. L'intégration matérielle physique ESP8266/DHT11 n'a **pas** été réalisée faute de matériel.

---

## 1. Synthèse générale

L'implémentation logicielle du prototype **MQTT / Mosquitto** côté Django (étapes 1 à 6 de [PLAN_IMPLEMENTATION_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/PLAN_IMPLEMENTATION_MQTT.md)) est **conforme** au cahier des charges initial et aux décisions validées :

- **Ingestion factorisée sans duplication :** `Dhtviews.perform_create()` (`POST /post/`) et `process_mqtt_message()` délèguent tous deux exactement au même service métier `ingest_measurement()` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L179-L228)), en préservant intégralement le comportement historique de l'API REST.
- **Contrat MQTT strict :** topic unique `coldchain/measurements`, `QoS 0`, validation stricte du payload JSON (`temperature`, `humidity`, `device_uid` obligatoire côté MQTT), rejet des payloads malformés, capteurs inconnus/inactifs et réfrigérateurs inactifs sans interrompre le subscriber.
- **Processus distinct robuste :** la commande `python manage.py run_mqtt_subscriber` ([DHT/management/commands/run_mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/run_mqtt_subscriber.py)) repose sur `paho-mqtt==2.2.0` (`CallbackAPIVersion.VERSION2`), gère les reconnexions via la boucle unique `loop_forever()` et appelle `close_old_connections()` pour éviter les connexions SQLite obsolètes.
- **Validation logicielle complète :** les `75` tests unitaires/intégration (dont `15` tests dédiés à la factorisation d'ingestion et à MQTT) ont été re-vérifiés avec succès pendant cet audit, en complément du test bout-en-bout local avec Mosquitto déjà exécuté à l'Étape 5 sur base SQLite isolée ([db_isolated.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.tmp_mqtt_test/db_isolated.sqlite3)).
- **Limites clairement bornées :** le matériel physique **ESP8266 + DHT11**, son firmware client, le durcissement sécurité de Mosquitto hors réseau local et le déploiement **HTTPS** restent hors périmètre réalisé à ce stade.

---

## 2. Tableau de conformité des exigences

| N° | Exigence vérifiée | Statut | Preuves et observations |
| --- | --- | --- | --- |
| 1 | Dépendance Paho MQTT et configuration | **COMPLET** | `paho-mqtt==2.2.0` figé dans [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt#L8) et présent dans `.venv`. Paramètres `MQTT_BROKER_HOST` (`127.0.0.1`), `MQTT_BROKER_PORT` (`1883`), `MQTT_TOPIC` (`coldchain/measurements`), `MQTT_QOS` (`0`), `MQTT_KEEPALIVE` (`60`), `MQTT_CLIENT_ID` (`coldchain-django-subscriber`) et `_get_int_env()` dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L157-L170) ; clés vides correspondantes dans [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example#L12-L17). |
| 2 | Topic `coldchain/measurements` et `QoS 0` | **COMPLET** | Défauts `MQTT_TOPIC = 'coldchain/measurements'` et `MQTT_QOS = 0` dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L167-L168), utilisés dans `build_mqtt_client()` et `on_connect()` (`mqtt_client.subscribe(target_topic, qos=target_qos)`) dans [DHT/mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/mqtt_subscriber.py#L58-L82). |
| 3 | Validation stricte des messages JSON | **COMPLET** | `parse_mqtt_measurement_payload()` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L140-L176)) exige UTF-8, un objet JSON valide, les 3 clés obligatoires (`temperature`, `humidity`, `device_uid`), rejette `NaN`/`Infinity`/`-Infinity` via `_reject_json_constant`, rejette booléens, chaînes, `null` et `device_uid` vide/non-chaîne, sans seuils arbitraires. |
| 4 | Réutilisation de `ingest_measurement()` par REST et MQTT | **COMPLET** | `Dhtviews.perform_create()` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L187-L204)) et `process_mqtt_message()` ([DHT/mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/mqtt_subscriber.py#L24-L55)) appellent tous deux `ingest_measurement()` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L179-L228)), sans duplication métier. |
| 5 | Rejet des capteurs inconnus ou inactifs | **COMPLET** | En MQTT, `allow_default_device=False` impose un `device_uid`. `ingest_measurement()` lève `SensorNotFoundError` si le capteur est absent et `InactiveEntityError("device_uid", ...)` si `sensor.is_active == False`. En REST : `404` / `400` ; en MQTT : `WARNING` journalisé et message ignoré. |
| 6 | Prise en compte des réfrigérateurs inactifs | **COMPLET** | `ingest_measurement()` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L201-L205)) lève `InactiveEntityError("refrigerator", ...)` si `not sensor.refrigerator.is_active`, empêchant toute création de mesure ou d'incident. |
| 7 | Enregistrement des mesures dans SQLite | **COMPLET** | `Measurement.objects.create(...)` exécuté dans `with transaction.atomic():` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L207-L214)). Vérifié en tests automatisés (`75/75`) et constaté dans la base isolée [db_isolated.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.tmp_mqtt_test/db_isolated.sqlite3) lors de l'Étape 5. |
| 8 | Mise à jour de `Sensor.last_seen_at` | **COMPLET** | `Sensor.objects.filter(pk=sensor.pk).update(last_seen_at=instance.recorded_at)` dans la même transaction atomique ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L214)), vérifié en tests unitaires et dans [db_isolated.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.tmp_mqtt_test/db_isolated.sqlite3). |
| 9 | Déclenchement des incidents et notifications existants | **COMPLET** | `process_measurement_incident_with_status(instance)` puis `send_resolution_notifications(incident)` ou `process_incident_escalations(incident)` isolés dans `try/except` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L216-L226)), réutilisant intégralement [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py). |
| 10 | Gestion des erreurs, reconnexions et arrêt du subscriber | **COMPLET** | Isolation `try/except` dans `process_mqtt_message()`, `reconnect_on_failure=True`, ré-abonnement dans `on_connect()`, aucune boucle concurrente dans `on_disconnect()`, boucle unique `loop_forever()`, arrêt `KeyboardInterrupt` + `client.disconnect()` dans `run_mqtt_subscriber()`. *(Note : lors du test bout-en-bout en tâche de fond à l'Étape 5, l'arrêt a été fait par terminaison de tâche ; le chemin `KeyboardInterrupt` / `Ctrl+C` est vérifié par mock unitaire.)* |
| 11 | Isolation des connexions à la base de données | **COMPLET** | `close_old_connections()` appelé en entrée et en `finally` de `process_mqtt_message()` ainsi qu'en `finally` de `run_mqtt_subscriber()` ([DHT/mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/mqtt_subscriber.py#L26-L55)). Base [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) préservée intacte lors de tous les tests. |
| 12 | Conservation du comportement historique de l'API REST | **COMPLET** | `Dhtviews` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L187-L204)) et `DHT11serialize` ([DHT/serializers.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/serializers.py#L6-L20)) conservent `allow_default_device=True`, les statuts `201`/`400`/`404`, le format JSON `{"id", "temperature", "humidity", "date"}` et `GET /list/`. |
| 13 | Tests automatisés et test bout-en-bout avec Mosquitto | **COMPLET** *(logiciel)* | `15` tests MQTT/ingestion mockés dans `DHT/tests.py` (dans `75/75 OK`), plus essai bout-en-bout local déjà documenté à l'Étape 5 (`mosquitto_pub.exe → Mosquitto → run_mqtt_subscriber → db_isolated.sqlite3`). |
| 14 | Documentation de la future intégration ESP8266 | **COMPLET** *(préparation doc)* / **NON RÉALISÉ** *(matériel)* | [GUIDE_INTEGRATION_ESP8266_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/GUIDE_INTEGRATION_ESP8266_MQTT.md) documente contrat MQTT, flux cible, `127.0.0.1` vs IP LAN, prérequis, sécurité Mosquitto et comparaison MQTT/HTTPS. L'intégration physique ESP8266 + DHT11 et le firmware restent à réaliser quand le matériel sera disponible. |

---

## 3. Preuves techniques observées

### Fichiers applicatifs et de configuration vérifiés
- **[requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt#L8) :** `paho-mqtt==2.2.0` (import vérifié dans `.venv` : `2.2.0`).
- **[projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L28-L31) & [L153-L170](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L153-L170) :** valeurs MQTT par défaut sécurisées contre les variables vides via `_get_int_env()`, fréquence nominale `MEASUREMENT_INTERVAL_MINUTES = 20`, et constat que le serveur web actuel est en mode développement (`DEBUG = True`, `ALLOWED_HOSTS = ['*']`, sans configuration HTTPS).
- **[.env.example](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example#L12-L17) :** contient `MQTT_BROKER_HOST=`, `MQTT_BROKER_PORT=`, `MQTT_TOPIC=`, `MQTT_QOS=`, `MQTT_KEEPALIVE=`, `MQTT_CLIENT_ID=`. Contrôle de `.env` (clés uniquement, sans afficher les valeurs) : `.env` contient uniquement les 4 clés historiques (`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`) et n'a pas été modifié.
- **[DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L112-L228) :**
  - `SensorNotFoundError`, `InactiveEntityError`, `MqttPayloadError`.
  - `_parse_finite_float()`, `_normalize_device_uid()`, `_reject_json_constant()`, `parse_mqtt_measurement_payload()`, `ingest_measurement()`.
- **[DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L187-L204) :** `Dhtviews.perform_create()` délègue à `ingest_measurement(..., allow_default_device=True)` et convertit `SensorNotFoundError` en `NotFound` (`404`) et `InactiveEntityError` en `ValidationError` (`400`).
- **[DHT/mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/mqtt_subscriber.py#L1-L149) :** `process_mqtt_message()`, `build_mqtt_client()`, `run_mqtt_subscriber()` conformes à Paho v2.
- **[DHT/management/commands/run_mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/run_mqtt_subscriber.py#L1-L20) :** commande Django dédiée affichant le résumé de démarrage puis `Subscriber MQTT arrêté proprement.` à la sortie.
- **[DHT/tests.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py#L1976-L2314) :** classes `MqttConfigurationStep1Tests`, `SharedIngestionServiceTests`, `MqttPayloadValidationStep3Tests`, `MqttSubscriberStep4Tests` (mock intégral de `mqtt.Client`, `send_mail`, `telebot.TeleBot`), en plus de `LegacyCompatibilityTests` ([L455-L560](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py#L455-L560)) et `IncidentManagementTests` ([L561-L812](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py#L561-L812)).
- **[GUIDE_INTEGRATION_ESP8266_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/GUIDE_INTEGRATION_ESP8266_MQTT.md) :** guide complet conforme au plan et exempt de code Arduino/firmware.

---

## 4. Tests réellement exécutés et résultats

### A. Vérifications exécutées en direct pendant cet audit (TASK 08.6, en lecture seule)

| Vérification / Commande | Résultat observé |
| --- | --- |
| `.\.venv\Scripts\python.exe -m py_compile DHT\services.py DHT\api.py DHT\mqtt_subscriber.py DHT\management\commands\run_mqtt_subscriber.py projet\settings.py` | **OK** (code de sortie `0`) |
| `.\.venv\Scripts\python.exe manage.py check` | **OK** (`System check identified no issues (0 silenced).`) |
| `.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run` | **OK** (`No changes detected`) |
| `.\.venv\Scripts\python.exe manage.py test` *(base de test éphémère Django, notifications entièrement mockées)* | **OK** (`Ran 75 tests in 64.447s — OK`, dont les 15 tests MQTT/ingestion et tous les tests REST/incidents/admin/IA C1) |
| Contrôle de [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) après tests (`SHA256` et comptages SQLite) | **Intacte** (`SHA256` : `7FD7C6E979DF81306D9A0A57A4C3A8E65873FD1EE695E9349D942D736A0EDFB5`, `2` mesures historiques, `0` incident, `esp8266-001.last_seen_at = None`) |
| Contrôle de [db_isolated.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.tmp_mqtt_test/db_isolated.sqlite3) *(artefact conservé du test Étape 5)* | Contient `4` mesures, `1` incident (`HIGH_TEMP`), `esp8266-001.last_seen_at = 2026-12-26 15:47:12.023395` |

### B. Résultats déjà documentés et observés avant cet audit (Étape 5 — non relancés ici pour respecter l'interdiction de toucher au service Mosquitto)

- **Test bout-en-bout logiciel local (`mosquitto_pub.exe → Mosquitto 127.0.0.1:1883 → run_mqtt_subscriber → db_isolated.sqlite3`) :**
  1. Payload valide `{"temperature": 5.2, "humidity": 65.0, "device_uid": "esp8266-001"}` → enregistré (`id=3`), `last_seen_at` mis à jour.
  2. Payload JSON invalide `{invalid json` → ignoré avec `WARNING`, subscriber maintenu actif.
  3. Capteur inconnu `unknown-sensor` → ignoré avec `WARNING`, subscriber maintenu actif.
  4. Payload valide hors plage `{"temperature": 9.8, "humidity": 62.0, "device_uid": "esp8266-001"}` → enregistré (`id=4`), `Incident #1` ouvert (`OPEN`, `HIGH_TEMP`), aucune notification réelle envoyée (notifications neutralisées et mockées).

---

## 5. Limites et tâches restantes

1. **Ce qui fonctionne et a été testé localement :**
   - Couche Django MQTT complète (`paho-mqtt==2.2.0`, configuration, validation JSON stricte, `ingest_measurement()` partagée avec REST `/post/`, gestion d'incidents, isolation DB et `75/75` tests automatisés) + parcours logiciel local complet via Mosquitto sur base isolée.
2. **Ce qui est seulement documenté :**
   - Le protocole et le raccordement futur de l'ESP8266 via MQTT et l'articulation avec REST HTTPS ([GUIDE_INTEGRATION_ESP8266_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/GUIDE_INTEGRATION_ESP8266_MQTT.md)).
   - Les variables `MQTT_*` dans [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example) (non copiées dans `.env`, le code utilisant ses valeurs par défaut locales).
3. **Ce qui nécessite encore le matériel ESP8266 / DHT11 :**
   - Branchement physique ESP8266 + DHT11, développement du sketch Arduino client (`20 min` par défaut, filtrage `NaN`, connexion Wi-Fi vers l'IP LAN du poste broker), et tests réels sur réseau Wi-Fi local.
   - Rappel IA C1 : en conditions réelles ESP8266, la gigue Wi-Fi sur l'horodatage serveur (`recorded_at`) fera retourner `prediction_15m = null` tant que la règle stricte `{1, 5, 10, 20}` min de [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py#L120-L128) n'est pas élargie.
4. **Ce qui nécessite une configuration de sécurité du broker avant utilisation sur un réseau réel :**
   - `C:\Program Files\mosquitto\mosquitto.conf` écoute sur `0.0.0.0:1883` avec `allow_anonymous true` et sans TLS : avant tout usage hors poste local/LAN privé de laboratoire, il faudra activer l'authentification par utilisateur/mot de passe, des ACL par topic, le pare-feu Windows restreint au profil Privé (en LAN) et/ou TLS (MQTTS `8883`).
5. **Ce qui reste à faire pour le déploiement HTTPS cible (PythonAnywhere) :**
   - Passer [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L26-L31) en mode production (`DEBUG = False`, `DJANGO_SECRET_KEY` dans `.env`, `ALLOWED_HOSTS`, `STATIC_ROOT` / `CSRF_TRUSTED_ORIGINS`), configurer l'hébergement WSGI HTTPS, finaliser les variables d'alerting (`.env`) et planifier `check_incident_escalations`, puis configurer le client ESP8266 vers `https://<domaine>/post/` (la voie REST HTTPS ne nécessitant ni Mosquitto ni `run_mqtt_subscriber`).

---

## 6. Conclusion sur la conformité

**CONFORME AU PÉRIMÈTRE LOGICIEL VALIDÉ (ÉTAPE 1 À 6) — INTÉGRATION PHYSIQUE NON RÉALISÉE (EN ATTENTE DU MATÉRIEL)**

Toute l'architecture logicielle MQTT prévue par [PLAN_IMPLEMENTATION_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/PLAN_IMPLEMENTATION_MQTT.md) (étapes 1 à 6) est implémentée proprement, sans duplication métier avec l'API REST `/post/`, vérifiée par `75/75` tests automatisés pendant cet audit et par un essai logiciel bout-en-bout avec Mosquitto sur base isolée. En revanche, conformément aux contraintes et à l'absence de matériel physique, **l'intégration matérielle ESP8266/DHT11, le firmware associé, la sécurisation réseau de Mosquitto et le déploiement HTTPS restent à effectuer ultérieurement**.
