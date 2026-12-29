# PLAN_IMPLEMENTATION_MQTT — Plan technique d'intégration du prototype MQTT / Mosquitto

Plan technique ordonné pour intégrer le prototype **MQTT / Mosquitto** dans **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`), conformément à [AUDIT_PREPARATION_MQTT.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_PREPARATION_MQTT.md) et au cahier des charges initial.

> **Statut :** planification uniquement. Aucun code modifié, aucune dépendance installée, aucune migration, aucun matériel connecté, aucune notification réelle envoyée et aucun commit/push. **En attente de validation avant implémentation.**

---

## Architecture cible (REST existant + prototype MQTT sans duplication)

```text
Voie existante (inchangée) :
  Client HTTP/HTTPS ──▶ POST /post/ (DHT/api.py) ────────┐
                                                         ▼
                                            ingest_measurement() [DHT/services.py]
                                              ├─ Validation Sensor / Refrigerator actifs
                                              ├─ Measurement.objects.create() + last_seen_at
                                              ├─ process_measurement_incident_with_status()
                                              └─ Notifications isolées (Gmail + Telegram)
                                                         ▲
Voie prototype MQTT :                                    │
  ESP8266 (ou mosquitto_pub) ──▶ Mosquitto (:1883) ──▶ run_mqtt_subscriber (processus distinct)
```

---

## Plan ordonné d'implémentation

### Étape 1 — Dépendance `paho-mqtt` et configuration minimale du broker
- **Fichiers concernés :** [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt), [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py), [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example).
- **Modifications prévues :**
  - Installer `paho-mqtt` dans `.venv` et figer sa version dans `requirements.txt`.
  - Ajouter dans `projet/settings.py` la configuration minimale lue via `os.environ` avec valeurs par défaut locales :
    - `MQTT_BROKER_HOST` (défaut `"127.0.0.1"`)
    - `MQTT_BROKER_PORT` (défaut `1883`)
    - `MQTT_TOPIC` (défaut `"coldchain/measurements"`)
    - `MQTT_KEEPALIVE` (défaut `60`)
    - `MQTT_CLIENT_ID` (défaut `"coldchain-django-subscriber"`)
  - Ajouter les clés vides correspondantes dans `.env.example` (`MQTT_BROKER_HOST=`, `MQTT_BROKER_PORT=`, `MQTT_TOPIC=`), sans modifier `.env` automatiquement.
- **Risques éventuels :** incompatibilité de signature `CallbackAPIVersion` entre `paho-mqtt` 1.x et 2.x ; erreur `ValueError` si une variable d'environnement entière est laissée vide (`""`) dans `.env` (prévoir un helper de lecture avec repli sûr).
- **Tests de validation :** import de `paho.mqtt.client`, `manage.py check`, test unitaire vérifiant les valeurs par défaut dans `settings`.

---

### Étape 2 — Factorisation de l'ingestion des mesures (REST `/post/` et MQTT)
- **Fichiers concernés :** [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py), [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py).
- **Modifications prévues :**
  - Extraire la séquence actuellement dans `Dhtviews.perform_create()` (`DHT/api.py`) vers une fonction partagée dans `DHT/services.py`, par exemple `ingest_measurement(*, temperature, humidity, device_uid=None)` :
    1. Résolution du `device_uid` (repli `"esp8266-001"` si absent en REST) et vérification `Sensor` existant / actif + `Refrigerator` actif ;
    2. Transaction atomique : création de `Measurement` et mise à jour de `Sensor.last_seen_at` ;
    3. Appel à `process_measurement_incident_with_status(instance)` ;
    4. Appel isolé (`try/except` journalisé) à `send_resolution_notifications(incident)` ou `process_incident_escalations(incident)`.
  - `Dhtviews.perform_create()` délègue à `ingest_measurement(...)` et conserve exactement les mêmes codes HTTP (`404` capteur inconnu, `400` capteur/réfrigérateur inactif, `201` créé) et le même format JSON `{"id", "temperature", "humidity", "date"}`.
- **Risques éventuels :** régression sur un code de statut REST (`404` vs `400`) ou sur l'isolation d'erreur de notification.
- **Tests de validation :** exécution complète des `60` tests existants (`manage.py test`) garantissant zéro modification de comportement sur `/post/`, `/list/`, incidents et notifications.

---

### Étape 3 — Convention de topic MQTT et format JSON minimal
- **Fichiers concernés :** `DHT/mqtt_subscriber.py` (à créer), [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py).
- **Modifications prévues :**
  - **Topic retenu :** `coldchain/measurements` (unique et configurable via `MQTT_TOPIC`).
  - **Payload JSON minimal strict :**
    ```json
    {
      "temperature": 4.8,
      "humidity": 52.0,
      "device_uid": "esp8266-001"
    }
    ```
  - Aucune donnée superflue ni horodatage client requis (`recorded_at` reste généré côté Django).
- **Risques éventuels :** `json.loads()` accepte `NaN` / `Infinity` par défaut en Python, et `isinstance(True, float/int)` vaut `True` pour `int` → exiger des flottants finis (`math.isfinite`) non booléens et un `device_uid` texte non vide.
- **Tests de validation :** tests unitaires de validation de payload (valide, `NaN`, `Infinity`, booléen, champ manquant, type invalide, chaîne vide).

---

### Étape 4 — Subscriber Django en processus distinct, validation et tolérance aux pannes
- **Fichiers concernés :** `DHT/mqtt_subscriber.py` (à créer), `DHT/management/commands/run_mqtt_subscriber.py` (à créer).
- **Modifications prévues :**
  - Créer la commande Django bloquante `python manage.py run_mqtt_subscriber` exécutée en **processus distinct** du serveur web Django.
  - À la connexion (`on_connect`), souscrire automatiquement à `MQTT_TOPIC` (ré-abonnement automatique en cas de reconnexion broker), puis écouter via `loop_forever()` avec gestion propre de l'arrêt (`KeyboardInterrupt` / `disconnect()`).
  - Isoler la logique de traitement d'un message dans une fonction pure/testable `handle_mqtt_payload(raw_payload)` :
    - Décodage UTF-8 et parsing JSON strict ;
    - Appels `close_old_connections()` avant accès ORM dans le worker longue durée ;
    - Appel à `ingest_measurement(...)` (étape 2) : réutilise sans aucune duplication la logique d'incidents et notifications ;
    - Bloc `try/except Exception` global journalisé (`logger.warning` / `logger.exception`) garantissant qu'un message malformé, un capteur inconnu/inactif, une erreur SQLite passagère ou une erreur d'alerte **n'arrête jamais le subscriber**.
- **Risques éventuels :** contention SQLite (`database is locked`) si le subscriber et le serveur web écrivent simultanément ; connexion SQLite obsolète sur un processus longue durée ; boucle d'erreurs si Mosquitto est arrêté.
- **Tests de validation :** tests unitaires directs de `handle_mqtt_payload()` et des callbacks `on_connect`/`on_message` avec client Paho mocké, couvrant tous les cas d'erreur sans arrêt du subscriber.

---

### Étape 5 — Tests unitaires mockés (sans broker réel ni envoi réel)
- **Fichiers concernés :** [DHT/tests.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py).
- **Modifications prévues :** ajouter une suite `MqttPrototypeTests` (`100 %` mockée sur `paho.mqtt.client.Client`, `send_mail`, `telebot.TeleBot`) vérifiant :
  - Identité du traitement métier entre REST `/post/` et MQTT (`Measurement`, `Sensor.last_seen_at`, `Incident`, `Notification`) ;
  - Ouverture (`LOW_TEMP`/`HIGH_TEMP`), mise à jour et fermeture d'incident via MQTT simulé ;
  - Rejet sans crash sur JSON invalide, UTF-8 invalide, `NaN`/`Infinity`, booléens, champs manquants, `device_uid` inconnu/inactif, réfrigérateur inactif ;
  - Vérification de `call_command("run_mqtt_subscriber")` avec client mocké (`connect`, `subscribe` dans `on_connect`, `loop_forever`).
- **Risques éventuels :** oubli d'un mock d'envoi email/Telegram lors d'un test créant une anomalie (parade : `@patch` systématique + `TEST_SETTINGS`).
- **Tests de validation :** `py_compile`, `manage.py check`, `makemigrations --check --dry-run`, `manage.py test` complet.

---

### Étape 6 — Test logiciel local avec Mosquitto (avant connexion matérielle)
- **Fichiers concernés :** aucun fichier applicatif modifié.
- **Procédure de validation prévue :**
  1. Vérifier que le service Windows `mosquitto` tourne sur `127.0.0.1:1883` (`Get-Service mosquitto`).
  2. Préserver `db.sqlite3` (travailler sur copie isolée ou après sauvegarde préalable) et veiller à ne pas déclencher d'alertes réelles intempestives (mesures de test dans la plage `2–8 °C` ou environnement de test).
  3. Démarrer `.\.venv\Scripts\python.exe manage.py run_mqtt_subscriber` dans un terminal dédié.
  4. Publier via `mosquitto_pub.exe` un payload JSON valide, puis un payload invalide.
  5. Vérifier : enregistrement de `Measurement`, mise à jour de `Sensor.last_seen_at`, apparition dans `/api/dashboard/` et ECharts, et poursuite de l'écoute après le message invalide.
- **Risques éventuels :** ajout de mesures de test dans la base de production locale ; envoi d'alertes réelles si une mesure hors `2–8 °C` est publiée alors que `.env` a des destinataires configurés.

---

### Étape 7 — Préparation ultérieure du client ESP8266 / DHT11 (après validation matérielle)
- **Fichiers concernés :** futur sketch Arduino/ESP8266 (hors étape Django tant que le matériel n'est pas disponible) et mise à jour documentaire ([README.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/README.md)).
- **Travaux futurs prévus :**
  - Prototype MQTT ESP8266 : Wi-Fi + `DHT` (filtrage `!isnan(t) && !isnan(h)`) + `PubSubClient` publiant sur `coldchain/measurements` vers `<IP_PC>:1883` (avec règle pare-feu Windows TCP `1883` restreinte au profil réseau **Privé**) ;
  - Client REST HTTPS cible : `WiFiClientSecure` + `HTTPClient` vers `https://<domaine>/post/` avec fréquence configurable (`20 minutes` par défaut).
- **Risques éventuels :** blocage pare-feu Windows sur `1883` en LAN ; gigue horodatage ESP8266 vis-à-vis de la règle exacte C1 (`ml_service.py`).

---

## Décisions nécessitant ta validation avant implémentation

1. **Format du topic MQTT :** utiliser un topic unique `coldchain/measurements` (avec `device_uid` dans le JSON), ou un topic hiérarchique par capteur (`coldchain/<device_uid>/measurements`) ?
2. **Champ `device_uid` dans le JSON MQTT :** le rendre **obligatoire** dans les messages MQTT, ou **optionnel** avec repli sur `"esp8266-001"` comme sur `POST /post/` ?
3. **Niveau de QoS MQTT par défaut :** `QoS 1` (livraison au moins une fois) ou `QoS 0` ?
4. **Isolement des données pour le test `mosquitto_pub` (Étape 6) :** confirmer le test sur une copie isolée (sans ajouter de fausses mesures à `db.sqlite3`).
5. **Périmètre immédiat à autoriser :** valider si la prochaine tâche doit implémenter uniquement les **Étapes 1 à 5 (et 6 en local isolé)** côté Django, sans créer de sketch ESP8266 tant que le matériel n'est pas disponible.

**En attente de ta validation avant toute modification de code ou installation de dépendance.**
