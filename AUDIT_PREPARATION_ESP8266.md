# AUDIT_PREPARATION_ESP8266 — Audit technique de préparation matérielle (ESP8266 / DHT11)

Audit strictement en lecture seule évaluant la préparation du projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`) à recevoir les mesures d'un futur module **ESP8266 + capteur DHT11** via HTTPS REST API.

> **Avertissement matériel & contraintes respectées :** aucun matériel ESP8266/DHT11 n'est connecté et aucun test matériel réel n'a été effectué. Aucun fichier existant modifié, aucun code Arduino créé, aucune migration ajoutée, [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) inchangée, aucune notification réelle envoyée et aucun commit/push effectué.

---

## 1. Synthèse des 9 vérifications demandées

| N° | Point vérifié | Constats réels dans le code et la configuration | Fichiers vérifiés |
| --- | --- | --- | --- |
| 1 | Endpoint REST d'ingestion | `POST /post/` actif (`Dhtviews(generics.CreateAPIView)`), slash final obligatoire (`APPEND_SLASH = True`), `AllowAny` sans CSRF requis pour client anonyme sans cookie | [DHT/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/urls.py), [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L195-L237) |
| 2 | Champs JSON attendus | `temperature` (`FloatField`, requis), `humidity` (`FloatField`, requis), `device_uid` (`CharField(write_only=True, required=False, allow_blank=False)`, défaut `"esp8266-001"`). Réponse `201 Created` avec `id`, `temperature`, `humidity`, `date` | [DHT/serializers.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/serializers.py#L6-L20), [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L34) |
| 3 | Association capteur → réfrigérateur | Recherche `Sensor` par `device_uid` (`404` si inconnu, `400` si capteur inactif ou réfrigérateur inactif), enregistrement atomique `Measurement(refrigerator=sensor.refrigerator, sensor=sensor)` + MAJ `Sensor.last_seen_at`. Base actuelle : `FRIGO-01` (`2.0–8.0 °C`, actif) + `esp8266-001` (`DHT11`, actif) | [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py#L13-L82), [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L199-L221), [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) |
| 4 | Validations et gestion d'erreurs | Rejet `NaN`, champs manquants, valeurs non numériques et `device_uid=""` en `HTTP 400` ; `404` si capteur absent. Pas de contrôle de plage physique DHT11 (`[0..100] %` humidité) dans le serializer | [DHT/serializers.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/serializers.py), [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L199-L215) |
| 5 | Traitement automatique des incidents | `process_measurement_incident_with_status(instance)` ouvre `LOW_TEMP` (`< min_temp`) ou `HIGH_TEMP` (`> max_temp`), garantit un seul `OPEN` par réfrigérateur, MAJ min/max/compteur, ou ferme automatiquement avec `closed_at` et `duration_seconds` | [DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py), [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L222) |
| 6 | Déclenchement des notifications | Sur anomalie : `process_incident_escalations()` (N1 Technicien `0 s`, N2 Manager `+1 h`, N3 CEO `+2 h`) ; sur clôture : `send_resolution_notifications()`. Isolé dans `try/except` pour ne jamais bloquer la sauvegarde `201`. En base/`.env` actuels : les destinataires par rôle ne sont pas encore renseignés | [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L224-L236), [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py) |
| 7 | Configuration HTTPS & futur déploiement | Serveur actuellement en **HTTP local** (`DEBUG = True`, `ALLOWED_HOSTS = ['*']`, sans `STATIC_ROOT`, sans `CSRF_TRUSTED_ORIGINS`, sans `DJANGO_SECRET_KEY` dans `.env`, pas de configuration PythonAnywhere) | [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L26-L31) |
| 8 | Documentation ESP8266 disponible | [README.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/README.md) documente `POST /post/` et `{"temperature", "humidity"}`, mais **est obsolète** (mentionne encore l'ancien seuil `> 25 °C` et `Dht11`, omet `device_uid`, la plage `2–8 °C`, `MEASUREMENT_INTERVAL_MINUTES = 20` et l'URL HTTPS) | [README.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/README.md), [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L153) |
| 9 | Incompatibilités backend / Arduino C++ | Identifiées en section `4` (slash final `/post/`, gigue horodatage vs règle exacte IA C1, filtrage `isnan()` avant JSON, `Content-Type: application/json`, fréquence gérée côté firmware) | [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py#L120-L128), [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py) |

---

## 2. Classement de l'état de préparation

### 2.1 Éléments déjà prêts
- **API d'ingestion compatible ESP8266 :** `POST /post/` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py)) accepte directement `{"temperature": <float>, "humidity": <float>}` (et `"device_uid"` optionnel) en `application/json`, sans exiger de cookie CSRF pour un client sans session, et retourne `HTTP 201 Created`.
- **Base et entités par défaut :** `FRIGO-01` (`2.0` à `8.0 °C`, actif) et `esp8266-001` (`DHT11`, actif) existent déjà dans [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3).
- **Chaîne métier complète côté Django :** validation capteur/réfrigérateur actif, mise à jour de `Sensor.last_seen_at`, moteur d'incidents ([DHT/services.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/services.py)), escalade/résolution isolée ([DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py)), dashboard temps réel et tests (`60/60 OK`).
- **Référence nominale de fréquence :** `MEASUREMENT_INTERVAL_MINUTES = 20` configuré dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L153).

### 2.2 Éléments partiellement prêts
- **Notifications sur anomalie réelle :** le code d'envoi Gmail/Telegram et les `3` groupes (`TECHNICIAN`, `MANAGER`, `CEO`) existent, mais les `6` variables de routage par rôle dans `.env` (`EMAIL_*`, `TELEGRAM_*_CHAT_ID`) et les comptes `auth_user` restent à renseigner manuellement pour que les alertes partent réellement à réception d'une mesure ESP8266.
- **Prédiction IA C1 sous flux réel :** [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py) est intégré à `/api/dashboard/`, mais exige un intervalle exact dans `{1, 5, 10, 20}` minutes (`60`, `300`, `600`, `1200 s`) sans tolérance temporelle.
- **Documentation ESP8266 :** [README.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/README.md) couvre encore uniquement le TP1 (`> 25 °C`, HTTP local) et doit être actualisé avec le contrat complet (`device_uid`, `2–8 °C`, `20 min`, HTTPS).

### 2.3 Éléments manquants
- **Code Arduino / ESP8266 (`.ino`) :** aucun sketch ESP8266 + DHT11 (connexion Wi-Fi, lecture DHT11 avec contrôle `isnan`, boucle/temporisation configurable à `20 minutes` par défaut, client `WiFiClientSecure` + `HTTPClient` vers `POST /post/`) n'existe dans le dépôt.
- **Déploiement HTTPS (PythonAnywhere) :** aucun hébergement HTTPS configuré pour le serveur Django (`DEBUG = True`, `ALLOWED_HOSTS = ['*']`, absence de `STATIC_ROOT` et de domaine HTTPS cible).
- **Tâche planifiée active d'escalade :** la commande `check_incident_escalations` n'est pas encore activée en tâche planifiée (Windows ou PythonAnywhere).

---

## 3. Incompatibilités éventuelles backend / programme Arduino C++

1. **Slash final obligatoire (`/post/` vs `/post`) :**
   - `APPEND_SLASH = True` ([projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py)) + `path("post/", ...)` ([DHT/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/urls.py)). Un `POST` envoyé sur `/post` sans `/` final échoue côté Django au lieu de rediriger le corps JSON. L'ESP8266 devra impérativement cibler `/post/`.
2. **Redirection HTTP → HTTPS incompatible avec `POST` :**
   - Si le serveur de production force une redirection HTTP `301`/`302` vers HTTPS, l'ESP8266 perd la charge JSON ou échoue. Le firmware doit appeler **directement** l'URL `https://<domaine>/post/` (et côté Django, ne pas compter sur une redirection `POST` HTTP→HTTPS).
3. **Gigue temporelle réelle vs règle exacte `ml_service.py` :**
   - `Measurement.recorded_at` étant horodaté côté serveur (`auto_now_add=True`), un cycle ESP8266 de `20 minutes` + latence Wi-Fi/TLS produira en pratique `20 min 01 s` ou `20 min 03 s` (`dt_minutes ≠ 20.0`). Tant qu'aucune tolérance explicite ne sera validée, `prediction_15m` restera à `null` sur ces trames réelles (sans affecter l'enregistrement `201` ni les incidents).
4. **Valeurs `NaN` du capteur DHT11 et format JSON strict :**
   - `DHT.readTemperature()` / `DHT.readHumidity()` en C++ renvoient `NaN` lors d'erreurs de lecture capteur ; envoyer `nan` dans du JSON provoque un échec `HTTP 400`. Le firmware devra vérifier `!isnan(t) && !isnan(h)` avant sérialisation JSON avec `Content-Type: application/json`.
5. **Absence d'authentification / jeton sur `POST /post/` :**
   - Accepté dans le cadre du TP local, mais à prendre en compte lors de l'exposition publique HTTPS sur PythonAnywhere.
6. **Contrôle distant de la fréquence :**
   - `MEASUREMENT_INTERVAL_MINUTES = 20` dans `projet/settings.py` est purement indicatif côté backend : `POST /post/` ne renvoie pas la fréquence dans sa réponse JSON ; la fréquence (`20 minutes` par défaut, configurable) doit être définie directement dans le firmware ESP8266.

---

## 4. Étapes nécessaires avant le premier test matériel réel

1. **Compléter la configuration d'exploitation :** créer le superutilisateur et les opérateurs (`/admin/`), renseigner dans `.env` les variables `EMAIL_*` et `TELEGRAM_*_CHAT_ID`, et vérifier le réseau/pare-feu local sur le port `8000` (pour test LAN HTTP préalable) ou préparer l'URL **HTTPS** cible (PythonAnywhere).
2. **Décider et activer (si souhaité) la tolérance temporelle IA :** définir si `ml_service.py` doit accepter une gigue légère autour de `{1, 5, 10, 20}` min avant les essais ESP8266 réels.
3. **Développer le firmware ESP8266 (`.ino`) :**
   - Câblage DHT11 + NodeMCU ESP8266 ;
   - Lecture DHT11 avec filtrage `isnan()` ;
   - Envoi JSON (`{"temperature": ..., "humidity": ..., "device_uid": "esp8266-001"}`) avec `Content-Type: application/json` vers `/post/` (HTTP local sur le même Wi-Fi puis HTTPS sur PythonAnywhere avec gestion TLS/certificat) ;
   - Intervalle d'envoi configurable fixé à `20 minutes` par défaut.
4. **Effectuer un essai à blanc côté serveur avant branchement matériel** (sans fausser `db.sqlite3`), puis valider la réception de la première mesure réelle ESP8266, la mise à jour de `Sensor.last_seen_at`, l'affichage sur le dashboard et l'ouverture/clôture d'un incident.

---

## Conclusion

**PARTIELLEMENT PRÊT** — Le backend Django REST (`POST /post/`, validation `DHT11serialize`, rattachement `Sensor → Refrigerator`, moteur d'incidents `2–8 °C`, escalade isolée et dashboard) est **prêt** à recevoir des requêtes JSON conformes ; en revanche, le programme **ESP8266 / DHT11**, la cible **HTTPS PythonAnywhere**, le renseignement des destinataires `.env`/utilisateurs, l'actualisation de `README.md` et la prise en compte de la gigue réseau pour l'IA C1 restent à compléter avant le premier test matériel réel en conditions complètes.
