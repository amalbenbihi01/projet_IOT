# AUDIT_PREPARATION_MQTT — Audit technique de préparation MQTT / Mosquitto

Audit strictement en lecture seule évaluant l'état actuel du projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`) vis-à-vis du futur prototype **MQTT / Mosquitto** prévu au cahier des charges.

> **Périmètre et contraintes respectés :** aucune modification de fichier existant, aucune installation de dépendance, aucun code Python ou Arduino créé, aucune migration ajoutée, [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) inchangée, aucun matériel connecté, aucune notification réelle envoyée et aucun commit/push effectué.

---

## 1. Synthèse des 10 vérifications demandées

| N° | Point audité | Constat réel observé | Fichiers / environnement vérifiés |
| --- | --- | --- | --- |
| 1 | Mosquitto installé ou configuré | **Absent du projet** (aucun fichier de conf broker dans le dépôt). **Présent sur l'hôte Windows** : installé dans `C:\Program Files\mosquitto`, service Windows `mosquitto` `Running` (`Automatic`) sur `0.0.0.0:1883` (`listener 1883 0.0.0.0`, `allow_anonymous true`) | Dépôt `Projet_Labo_Temp/`, `C:\Program Files\mosquitto\mosquitto.conf`, service Windows `mosquitto` |
| 2 | Dépendance Python MQTT (`paho-mqtt`) | **Absente** de [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt) et de l'environnement `.venv` (`pip list`) | [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt), `.venv` |
| 3 | Configurations MQTT dans le projet | **Aucune** configuration `MQTT_*` dans Django, `.env` ou `.env.example` | [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py), [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example), `.env` |
| 4 | Client MQTT / publisher / subscriber Django | **Aucun** module MQTT ni commande de souscription ; seule la commande `check_incident_escalations` existe | [DHT/management/commands/](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/check_incident_escalations.py), `DHT/` |
| 5 | Topics MQTT définis | **Aucun** topic défini dans le projet | Ensemble du dépôt (`Select-String` `mqtt\|mosquitto\|paho\|1883`) |
| 6 | Format JSON MQTT | **Aucun** format spécifique MQTT documenté ou implémenté (seul le JSON REST `DHT11serialize` existe) | [DHT/serializers.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/serializers.py#L6-L20) |
| 7 | Liaison MQTT ↔ `Sensor`, `Refrigerator`, `Measurement` | **Aucune** liaison MQTT implémentée ; les modèles cibles et les données par défaut (`FRIGO-01`, `esp8266-001`) existent déjà en base | [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py#L13-L82), [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) |
| 8 | Réutilisation incidents & notifications sans duplication | `DHT/services.py` et `DHT/notifications.py` sont déjà factorisés, mais la séquence d'ingestion (validation capteur/frigo + création `Measurement` + `last_seen_at` + appels incidents/notifications) est encore dans `Dhtviews.perform_create()` | [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L195-L237), [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py), [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py) |
| 9 | Éléments nécessaires pour ESP8266 / Mosquitto | Détaillés en section `4` (`paho-mqtt`, conf Django, topics/payload, fonction d'ingestion partagée, commande subscriber, sketch `PubSubClient`, pare-feu/LAN) | Architecture projet + `C:\Program Files\mosquitto\mosquitto.conf` |
| 10 | Distinction MQTT vs REST `POST /post/` | Détaillée en section `3` (flux asynchrone LAN/prototype vs API HTTP/HTTPS requête-réponse compatible PythonAnywhere) | [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py), [DHT/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/urls.py) |

---

## 2. Classement de l'état actuel

### 2.1 Éléments déjà disponibles
- **Broker Mosquitto sur l'hôte Windows :** installé dans `C:\Program Files\mosquitto\`, service actif sur `0.0.0.0:1883` (`allow_anonymous true` pour tests locaux).
- **Modèles et données cibles prêts :** `Refrigerator` (`FRIGO-01`, `2.0–8.0 °C`), `Sensor` (`esp8266-001`, `DHT11`, actif) et `Measurement` dans [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py).
- **Cœur métier réutilisable :** gestion automatique des incidents (`process_measurement_incident_with_status` dans [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py)) et escalade/résolution Gmail & Telegram (`process_incident_escalations` et `send_resolution_notifications` dans [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py)).

### 2.2 Éléments partiellement disponibles
- **Ingestion partagée :** le moteur d'incidents et les notifications sont déjà séparés des vues REST, **mais** l'enchaînement complet d'ingestion d'une mesure (vérification `Sensor.is_active` / `Refrigerator.is_active`, sauvegarde `Measurement`, mise à jour `Sensor.last_seen_at`, appel incidents et notifications) reste encapsulé dans `Dhtviews.perform_create()` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L198-L237)). Pour éviter toute duplication, cette séquence devra être extraite dans un service partagé (ou réutilisée proprement) avant de brancher un subscriber MQTT.

### 2.3 Éléments manquants dans le projet
- Dépendance `paho-mqtt` absente de [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt) et de `.venv`.
- Paramètres MQTT absents de [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py) et [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example) (`MQTT_BROKER_HOST`, `MQTT_BROKER_PORT`, `MQTT_TOPIC`, etc.).
- Convention de topics et schéma JSON MQTT documentés.
- Commande Django subscriber MQTT (ex. `manage.py run_mqtt_subscriber`) et tests unitaires mockés associés.
- Sketch Arduino ESP8266 client MQTT (`PubSubClient` + `DHT11`, sans `NaN`).

---

## 3. Distinction claire entre MQTT et l'endpoint REST `POST /post/`

| Critère | Endpoint REST `POST /post/` *(existant)* | Prototype MQTT / Mosquitto *(à réaliser)* |
| --- | --- | --- |
| **Protocole & modèle** | HTTP / HTTPS synchrone requête → réponse ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py)) | Publish / Subscribe asynchrone via broker Mosquitto (`TCP 1883`) |
| **Flux de données** | `ESP8266 → POST /post/ → Django → SQLite` | `ESP8266 (Pub) → Mosquitto → Subscriber Django (Sub) → SQLite` |
| **Processus serveur** | Requête gérée directement par le serveur WSGI Django | Nécessite un processus subscriber distinct connecté en continu au broker |
| **Compatibilité PythonAnywhere** | **Directe** (HTTPS REST standard) | **Non adaptée** en hébergement WSGI standard sans broker externe ni worker persistant |
| **Rôle dans le projet** | Chaîne principale d'acquisition et futur déploiement HTTPS | Prototype IoT complémentaire sur réseau local conformément au cahier des charges |

Les deux voies doivent aboutir au **même pipeline métier** (validation `Sensor`/`Refrigerator`, `Measurement`, `Incident`, `Notification`, `Dashboard`) sans supprimer ni casser `/post/`, `/list/` ou `/api/*`.

---

## 4. Incompatibilités potentielles et points de vigilance

1. **Duplication de logique métier à éviter :** ne pas réécrire la détection `2–8 °C` ni les notifications dans le futur subscriber MQTT ; factoriser l'ingestion depuis `Dhtviews.perform_create()` vers [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py).
2. **Concurrence SQLite :** un subscriber MQTT tournant en processus séparé en parallèle de `runserver` accédera au même fichier `db.sqlite3`. Les transactions courtes (`transaction.atomic()`) et les écritures atomiques existantes limitent les verrous `database is locked`, mais les opérations devront rester brèves et protégées contre les payloads malformés.
3. **Payloads invalides (`NaN`, JSON tronqué, capteur inconnu/inactif) :** le subscriber MQTT ne devra jamais planter en boucle sur un message malformé (journaliser l'erreur et continuer l'écoute).
4. **Sécurité Mosquitto (`0.0.0.0:1883` + `allow_anonymous true`) :** acceptable uniquement sur un réseau local privé de TP ; à restreindre ou authentifier en dehors de ce cadre.
5. **Règle IA C1 (`dt_minutes` exact) :** comme pour l'API REST, la gigue d'horodatage (`auto_now_add=True` à réception) s'appliquera aussi aux mesures ingérées via MQTT.

---

## 5. Étapes nécessaires avant le futur test MQTT

1. **Valider les conventions MQTT du prototype :** nom(s) de topic(s), format JSON (`{"temperature", "humidity", "device_uid"}`), port `1883`, QoS, et fréquence d'envoi (`20 min` par défaut ou fréquence de test rapide pour la démonstration).
2. **Installer `paho-mqtt`** dans `.venv` et l'ajouter à [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt).
3. **Factoriser l'ingestion de mesure** entre `Dhtviews.perform_create()` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py)) et [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py).
4. **Implémenter la configuration et la commande subscriber Django** (avec gestion des reconnexions, validation stricte JSON/capteur et tests unitaires mockés sans connexion réseau réelle).
5. **Vérifier le pare-feu Windows sur le profil Privé (port TCP `1883`)** puis effectuer un premier test logiciel local avec `mosquitto_pub` avant le branchement matériel ESP8266.

---

## Conclusion

**NON PRÊT** — Bien que le service Mosquitto tourne déjà sur la machine Windows (`0.0.0.0:1883`) et que les modèles, le moteur d'incidents et les notifications Django soient en place, **aucun composant logiciel MQTT n'existe encore dans le projet** (`paho-mqtt` absent, aucune configuration, aucun topic, aucun subscriber Django et aucun sketch ESP8266 MQTT).
