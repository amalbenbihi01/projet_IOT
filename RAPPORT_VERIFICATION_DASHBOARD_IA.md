# RAPPORT_VERIFICATION_DASHBOARD_IA — Vérification fonctionnelle du dashboard et de la prédiction C1

Compte rendu de la vérification fonctionnelle en conditions réelles du dashboard **Cold Chain Monitoring** après intégration du modèle IA multi-fréquences **C1** dans Django.

> **Contraintes respectées :** aucune donnée modifiée dans [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3), aucune fausse mesure insérée en base réelle, aucune modification du capteur, du modèle ou de [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib), aucune migration créée, aucun commit/push.

---

## 1. Protocole de vérification

Deux instances locales ont été vérifiées dans le navigateur (`visited_origins` : `http://127.0.0.1:8000` et `http://127.0.0.1:8001`, sans origine bloquée), puis arrêtées en fin de session :

1. **Serveur réel (`http://127.0.0.1:8000/`) :** démarré avec `manage.py runserver 127.0.0.1:8000 --noreload` directement sur la base réelle intacte ([db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3)).
2. **Serveur isolé temporaire (`http://127.0.0.1:8001/`) :** démarré sur une copie isolée hors dépôt (`scratch/test_verify.sqlite3`) afin de tester en navigateur réel une prédiction numérique C1 (`dt = 20 min`), un incident `OPEN`, un ACK et un commentaire sans altérer `db.sqlite3`.

---

## 2. Vérification sur les données réelles (`http://127.0.0.1:8000/`)

### 2.1 Chargement, cartes KPI, graphiques et historique
- **Chargement de `/` et des API :** `HTTP 200 OK` sur `/`, `/api/auth/me/`, `/api/dashboard/`, `/api/measurements/`, `/api/incidents/` (`304` sur cache statique CSS/JS).
- **4 cartes KPI relevées :**
  - **Température actuelle :** `23.5 °C` (`Hors plage`, plage `2.0 °C – 8.0 °C`).
  - **Humidité actuelle :** `55.0 %` (`Capteur esp8266-001`, `FRIGO-01 — Réfrigérateur Principal`).
  - **État du réfrigérateur :** `Alerte active` (badge `ALERT`, `Dernière mesure : 12/11/2026 09:09:39`).
  - **Prédiction IA (+15 min) :** badge **`Indisponible`**, texte **`Non disponible`**, sous-titre `Prédiction IA (+15 min) non activée pour le moment`.
- **Graphiques ECharts et tableau :**
  - Deux graphiques ECharts (`<canvas>` `558 × 320` px) rendus pour la température et l'humidité.
  - Tableau « Historique des mesures » non vide affichant les `2` mesures réelles (`23.5 °C / 55.0 %` et `24.5 °C / 54.0 %`).

### 2.2 Réponse JSON de `/api/dashboard/` (`200 OK`)
- **`prediction_15m` :** `null` *(conforme aux règles C1 : les 2 mesures existantes datées du `12/11/2026` à `09:05:29` et `09:09:39` ont un écart réel `dt ≈ 4.16 min`, non égal à `1`, `5`, `10` ou `20` min)*.
- **`status` :** `"ALERT"`.
- **`latest_measurement` :** `id=2`, `refrigerator_code="FRIGO-01"`, `sensor_uid="esp8266-001"`, `temperature=23.5`, `humidity=55.0`, `in_range=false`.
- **`open_incident` :** `null` ; `recent_measurements` : `2` entrées.

---

## 3. Vérification en environnement isolé (`http://127.0.0.1:8001/`)

Données temporaires injectées uniquement dans `scratch/test_verify.sqlite3` : deux mesures espacées exactement de `20 minutes` (`9.1 °C / 54.0 %` puis `9.6 °C / 55.0 %`), un incident `OPEN` (`HIGH_TEMP`) et un compte opérateur de test `verify_tech` (`TECHNICIAN`).

### 3.1 Prédiction IA numérique dans `/api/dashboard/` et sur la carte KPI
- **Réponse JSON `/api/dashboard/` (`HTTP 200 OK`) :**
  - `prediction_15m` : **`9.927240440925019`** *(contrôle croisé direct avec `rf_temp_15m_c1.joblib` sur la base scratch : `9.927240440925017`, identique à la précision flottante près sans arrondi artificiel)*.
- **Affichage carte « Prédiction IA (+15 min) » :**
  - Badge : **`Active`**
  - Valeur affichée : **`9.9 °C`**
  - Sous-titre : `Estimation Random Forest à +15 min`
- **Filtre de période (`range=1h` → `range=all`) :** passage sur `Dernière heure` (`GET /api/dashboard/?refrigerator=FRIGO-01&range=1h` `200 OK`, tableau réduit aux `2` mesures récentes) puis retour sur `Tout l'historique` (`4` mesures) avec maintien continu de la prédiction `9.9 °C`.

### 3.2 Parcours incidents, ACK et commentaires
- **Connexion opérateur :** `POST /api/auth/login/` (`verify_tech`) → **`HTTP 200 OK`**.
- **Acquittement (ACK) :** soumission de la note `"Vérification ACK C1"` via `POST /api/incidents/1/ack/` → **`HTTP 201 Created`** (`Incident #1 — Acquitté` / `OPEN (ACK reçu)`).
- **Commentaire opérateur :** soumission de `"Vérification commentaire C1"` via `POST /api/incidents/1/comment/` → **`HTTP 201 Created`**.
- **Confirmation UI et base scratch :** l'ACK et le commentaire apparaissent dans « Incident actif », « Historique des incidents » (`1 ACK / 1 comm.`) et « Détails », et sont bien enregistrés dans `DHT_acknowledgment` et `DHT_comment` de la copie scratch.

---

## 4. Erreurs JavaScript et erreurs HTTP relevées

- **Erreurs JavaScript :** `0` erreur console ou `pageerror` sur les deux serveurs.
- **Requêtes applicatives / API :** toutes en `200 OK`, `201 Created` ou `304 Not Modified` dans les logs des deux serveurs Django.
- **Observation mineure :** requêtes automatiques du navigateur sur `/favicon.ico` journalisées en `404` côté Django (aucun fichier `favicon.ico` défini dans le projet, sans impact sur le dashboard ni les API).

---

## 5. Intégrité finale du projet

- **Base réelle [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) :** intacte (`DHT_measurement count = 2`, `DHT_incident count = 0`).
- **Artefacts ML :** [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) (`1 867 705` octets) et [rf_temp_15m.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m.joblib) (`1 686 798` octets) intacts.
- **Contrôles Django :** `manage.py check` (`0` problème), `makemigrations --check --dry-run` (`No changes detected`), `manage.py test` (`51/51` tests OK lors de l'étape précédente sans modification applicative ultérieure).

---

## Conclusion

**VALIDÉ** — Le dashboard Cold Chain Monitoring, les graphiques ECharts, la gestion des incidents/ACK/commentaires et l'affichage de `prediction_15m` (à la fois `null` sur données réelles incompatibles et valeur numérique exacte sur mesures espacées de `20 min`) fonctionnent nominalement, sans modification de la base réelle.
