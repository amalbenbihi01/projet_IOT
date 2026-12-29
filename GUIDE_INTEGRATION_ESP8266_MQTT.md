# GUIDE_INTEGRATION_ESP8266_MQTT — Préparation à l'intégration future ESP8266 / DHT11 via MQTT

Document de référence technique préparant le raccordement futur d'un module **ESP8266 + capteur DHT11** au prototype **MQTT / Mosquitto** de l'application **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`).

> **Périmètre et état actuel :** aucun matériel ESP8266/DHT11 n'est connecté, aucun firmware ou sketch Arduino n'est fourni dans ce guide, et aucun fichier applicatif, `.env`, [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3), migration ou artefact IA C1 n'a été modifié. Ce guide formalise exclusivement le contrat MQTT, le flux de bout en bout, les prérequis, les limites de sécurité et l'articulation avec la future voie **REST HTTPS**.

---

## 1. Architecture cible et fonctionnement de bout en bout

Le fonctionnement complet lors de la future intégration suivra la chaîne ci-dessous :

```text
ESP8266 + DHT11 ──▶ Wi-Fi (LAN) ──▶ Mosquitto (:1883) ──▶ Subscriber Django ──▶ ingest_measurement() ──▶ SQLite
```

### Rôle de chaque maillon

1. **ESP8266 + DHT11 :** relève périodiquement la température et l'humidité (fréquence nominale configurable fixée à `20 minutes` par défaut dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L153)), vérifie côté capteur que les lectures sont valides (absence de `NaN`), puis sérialise un objet JSON minimal.
2. **Wi-Fi :** transporte le message sur le réseau local (LAN privé) jusqu'à la machine hébergeant le broker Mosquitto.
3. **Mosquitto :** broker MQTT recevant la publication sur le topic `coldchain/measurements` et la relayant aux clients abonnés (ici le subscriber Django).
4. **Subscriber Django ([DHT/mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/mqtt_subscriber.py) et [run_mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/run_mqtt_subscriber.py)) :**
   - s'exécute dans un processus distinct du serveur web Django via `python manage.py run_mqtt_subscriber` ;
   - utilise `paho-mqtt==2.2.0` (`CallbackAPIVersion.VERSION2`) avec la configuration lue dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L165-L170) ;
   - valide strictement le payload reçu via `parse_mqtt_measurement_payload()` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L140-L176)) ;
   - isole toute erreur de payload, de capteur ou d'ingestion afin de ne jamais interrompre l'écoute des mesures suivantes, tout en gérant `close_old_connections()` pour SQLite.
5. **`ingest_measurement()` ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L179-L228)) :**
   - applique exactement la même logique métier que l'endpoint REST `POST /post/` ;
   - vérifie que le capteur (`Sensor`) existe, est actif (`is_active=True`) et est rattaché à un réfrigérateur actif (`Refrigerator.is_active=True`) ;
   - crée `Measurement` (avec `recorded_at` horodaté côté serveur via `auto_now_add=True`) et met à jour `Sensor.last_seen_at` de manière atomique ;
   - déclenche `process_measurement_incident_with_status()` (ouverture, mise à jour ou clôture d'incident par rapport aux seuils du réfrigérateur, par défaut `2.0 °C` à `8.0 °C`) ;
   - déclenche de façon isolée les notifications d'escalade ou de résolution ([DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py)).
6. **SQLite ([db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3)) :** persiste mesures, capteurs, incidents et notifications, immédiatement exploitables par le dashboard et les API REST existantes (`/api/dashboard/`, `/list/`, `/admin/`).

---

## 2. Contrat MQTT exact

Le futur client ESP8266 devra respecter strictement le contrat ci-dessous, vérifié dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L165-L170), [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L112-L208) et [DHT/mqtt_subscriber.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/mqtt_subscriber.py#L22-L120) :

| Paramètre | Valeur / Règle exacte | Source dans le projet |
| --- | --- | --- |
| **Broker (`MQTT_BROKER_HOST`)** | Adresse IP LAN (ou hôte résolvable sur le réseau local) du poste hébergeant Mosquitto lors du raccordement ESP8266 ; `127.0.0.1` uniquement pour un subscriber/émetteur sur le même poste | [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L165) |
| **Port (`MQTT_BROKER_PORT`)** | `1883` pour le prototype local | [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L166) |
| **Topic (`MQTT_TOPIC`)** | `coldchain/measurements` (topic unique) | [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L167) |
| **QoS (`MQTT_QOS`)** | `0` | [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L168) |
| **Encodage du message** | UTF-8 contenant un **objet JSON** valide | [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L140-L157) |
| **Champs obligatoires** | `temperature`, `humidity`, `device_uid` | [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py#L159-L176) |

### Format JSON attendu

```json
{
  "temperature": 5.2,
  "humidity": 65.0,
  "device_uid": "esp8266-001"
}
```

### Règles de validation appliquées côté Django

- **`temperature` et `humidity` :** obligatoires, de type numérique JSON (`int` ou `float`), finis (`math.isfinite`). Les booléens (`true`/`false`), chaînes de caractères (`"5.2"`), `null`, `NaN`, `Infinity` et `-Infinity` sont **rejetés**. Aucune borne artificielle n'est ajoutée au parseur (les anomalies thermiques sont gérées ensuite par les seuils du réfrigérateur).
- **`device_uid` :** obligatoire en MQTT (`allow_default_device=False`), de type chaîne de caractères non vide après suppression des espaces (`.strip()`).
- **Correspondance en base Django :** `device_uid` doit correspondre à un objet `Sensor` existant et actif (`is_active=True`), rattaché à un objet `Refrigerator` actif (`is_active=True`) dans [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py#L13-L52) (exemple déjà présent en base : `esp8266-001` rattaché à `FRIGO-01`).
- **Horodatage :** aucun champ de date n'est attendu dans le payload MQTT ; `Measurement.recorded_at` est attribué automatiquement par Django à la réception.

---

## 3. Remarque réseau critique : `127.0.0.1` vs adresse IP du broker

- **`127.0.0.1` désigne toujours la machine locale (`localhost`) elle-même.**
- Sur le poste de développement où tournent à la fois Mosquitto et Django, le subscriber Django (`MQTT_BROKER_HOST=127.0.0.1`) et un outil local comme `mosquitto_pub.exe` peuvent utiliser `127.0.0.1`.
- **En revanche, l'ESP8266 ne doit jamais cibler `127.0.0.1` :** depuis le microcontrôleur, `127.0.0.1` pointe vers l'ESP8266 lui-même et la connexion MQTT échouera systématiquement.
- Lors de l'intégration matérielle sur réseau local, le futur client ESP8266 devra utiliser **l'adresse IP locale (LAN)** de la machine qui exécute Mosquitto (sur le même réseau Wi-Fi), et le pare-feu de cette machine devra autoriser le port TCP `1883` uniquement sur le profil réseau privé/local.

---

## 4. Prérequis matériels et logiciels avant une vraie intégration

### Prérequis matériels (non disponibles / non connectés à ce stade)

- Carte **ESP8266** (ex. NodeMCU / ESP-12E) et capteur **DHT11** avec câblage et alimentation stables.
- Réseau **Wi-Fi local** auquel l'ESP8266 et le poste hébergeant Mosquitto peuvent tous deux se connecter.

### Prérequis logiciels et d'exploitation côté serveur Django / Windows

1. **Environnement Python du projet :** environnement virtuel `.venv` opérationnel avec `paho-mqtt==2.2.0` installé ([requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt)).
2. **Broker Mosquitto actif :** service Windows `mosquitto` démarré et à l'écoute sur le port `1883`.
3. **Subscriber Django en cours d'exécution :** processus dédié lancé séparément du serveur web :
   `.\.venv\Scripts\python.exe manage.py run_mqtt_subscriber`
4. **Référentiel en base Django :** réfrigérateur (`Refrigerator`) actif et capteur (`Sensor`) actif créé dans Django Admin (`/admin/`) avec exactement le même `device_uid` que celui envoyé par l'ESP8266 (ex. `esp8266-001`).
5. **Pare-feu local (si tests depuis un ESP8266 sur LAN) :** autorisation entrante sur TCP `1883` limitée au réseau privé/local (ne pas ouvrir vers un réseau public ou Internet).
6. **Notifications et escalade (optionnel selon phase de test) :** variables Gmail/Telegram par rôle configurées dans `.env`, utilisateurs/groupes (`TECHNICIAN`, `MANAGER`, `CEO`) prêts et tâche planifiée `python manage.py check_incident_escalations` si les alertes réelles doivent partir.
7. **Remarque sur le modèle IA C1 ([DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py#L118-L130)) :** si l'intervalle réel entre deux mesures s'écarte exactement des pas `{1, 5, 10, 20}` minutes (par exemple à cause d'une légère gigue Wi-Fi), `prediction_15m` reste simplement à `null` sans impacter ni l'enregistrement des mesures ni le traitement des incidents.

### Prérequis logiciels côté futur client ESP8266 (à préparer uniquement lors de la phase firmware)

- Chaîne de compilation Arduino / ESP8266 et bibliothèques adaptées (Wi-Fi ESP8266, lecture DHT11, client MQTT) — **aucun sketch ni code n'est créé à cette étape**.
- Filtrage impératif des lectures `NaN` du DHT11 avant construction du JSON.
- Fréquence d'envoi configurable côté client fixée à `20 minutes` par défaut (`MEASUREMENT_INTERVAL_MINUTES = 20`).

---

## 5. Limites de sécurité de la configuration Mosquitto actuelle

La configuration observée dans `C:\Program Files\mosquitto\mosquitto.conf` comporte uniquement :

```text
listener 1883 0.0.0.0
allow_anonymous true
```

Cette configuration est **strictement réservée au prototype local / réseau local privé maîtrisé** et présente des limites de sécurité importantes :

- **Connexions anonymes autorisées (`allow_anonymous true`) :** aucun identifiant ni mot de passe n'est exigé ; tout équipement ayant accès au port `1883` peut publier ou s'abonner sur `coldchain/measurements` et injecter des mesures pour un `device_uid` actif connu.
- **Absence de chiffrement TLS :** sur le port `1883`, les messages MQTT transitent en clair sur le réseau.
- **Écoute sur toutes les interfaces (`0.0.0.0:1883`) :** le broker accepte les connexions depuis toutes les interfaces réseau de la machine.
- **Absence de contrôle d'accès par topic (ACL) :** aucune restriction par client ou par topic n'est configurée dans Mosquitto.

> **Règle d'exploitation :** ne jamais exposer ce broker `1883` sans authentification ni TLS sur Internet ou sur un réseau public/non maîtrisé.

---

## 6. Différence entre MQTT local et REST HTTPS futur

| Critère | Prototype MQTT local (actuel) | API REST HTTPS cible (futur déploiement) |
| --- | --- | --- |
| **Usage prévu par le cahier des charges** | Prototype de communication IoT locale avec Mosquitto | Voie cible de production pour l'ESP8266 vers le serveur hébergé (ex. PythonAnywhere) |
| **Protocole et port** | MQTT sur TCP port `1883` (en clair, réseau local) | HTTP/1.1 sur TLS (`HTTPS`, port `443`) |
| **Point d'entrée côté projet** | Broker Mosquitto → topic `coldchain/measurements` (QoS `0`) → `run_mqtt_subscriber` | Endpoint Django `POST /post/` (`APPEND_SLASH = True`, slash final obligatoire) dans [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L187-L204) |
| **Processus requis** | Nécessite Mosquitto actif **et** le processus distinct `python manage.py run_mqtt_subscriber` | Géré directement par le serveur web Django/WSGI (aucun broker ni subscriber requis) |
| **Champ `device_uid`** | **Obligatoire** dans le JSON (`allow_default_device=False`) | Optionnel dans le serializer (`allow_default_device=True`, repli sur `"esp8266-001"`) |
| **Retour vers le capteur** | Asynchrone (QoS `0`, pas de réponse applicative JSON renvoyée à l'émetteur) ; erreurs journalisées côté subscriber | Synchrone (`HTTP 201 Created` avec `{"id", "temperature", "humidity", "date"}`, ou `400`/`404` en cas d'erreur) |
| **Logique métier exécutée** | **`ingest_measurement()`** ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py)) : validation capteur/frigo, stockage `Measurement`, `last_seen_at`, incidents et notifications | **Exactement le même service `ingest_measurement()`** |

---

## 7. Récapitulatif de préparation (sans matériel)

- Le socle backend MQTT et le contrat d'interface sont prêts et vérifiés localement avec Mosquitto sur base isolée.
- Aucune implémentation de firmware ESP8266 / Arduino n'a été ajoutée à ce stade : elle interviendra uniquement lorsque le matériel ESP8266 + DHT11 sera disponible, en s'appuyant sur le contrat défini dans ce document (MQTT local sur IP LAN`:1883`) puis sur `POST https://<domaine>/post/` pour l'intégration HTTPS finale.
