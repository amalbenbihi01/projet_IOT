# AUDIT_INTEGRATION_IA — Audit de préparation à l'intégration IA (+15 min)

Audit technique en lecture seule dans `C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp` pour vérifier l'intégration du modèle `RandomForestRegressor` dans l'application Django **Cold Chain Monitoring**.

> **Contraintes respectées :** aucun fichier existant modifié, aucun code applicatif créé, aucune migration, aucune dépendance installée, aucun réentraînement, et [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) ainsi que le CSV source inchangés.

---

## 1. État actuel

### 1.1 Artefact IA vérifié
- **Chemin exact :** [DHT/ml/rf_temp_15m.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m.joblib) (`Exists: True`, taille : `1 686 798` octets ≈ `1.61 Mo`).
- **Chargement :** l'artefact se charge correctement avec `joblib.load(...)` et contient un dictionnaire structuré avec 20 clés :
  `model`, `model_type` (`RandomForestRegressor`), `feature_names`, `excluded_columns`, `target_column` (`target_temp_15m`), `step_seconds` (`60`), `window_minutes` (`15`), `horizon_minutes` (`15`), `buffer_gap_rows` (`30`), `is_synthetic_trained` (`True`), `dataset_rows_raw` (`43200`), `dataset_rows_usable` (`43170`), `splits`, `model_params`, `metrics`, `baseline_persistence`, `validation_trials`, `sklearn_version`, `pandas_version`, `trained_at`.
- **17 features exactes stockées dans l'artefact :**
  `['temperature_t', 'humidity_t', 'hour', 'minute', 'temp_lag_1', 'temp_lag_5', 'temp_lag_10', 'temp_lag_15', 'hum_lag_5', 'hum_lag_15', 'temp_diff_5', 'temp_diff_15', 'hum_diff_5', 'temp_mean_15', 'temp_std_15', 'temp_min_15', 'temp_max_15']`.
- **Exclusions confirmées :** `['Ambient_Temp', 'Door_Status', 'Compressor', 'Power_Status']`.
- **Compatibilité des versions :** artefact entraîné avec `scikit-learn 1.10.0` et `pandas 3.1.2`, identiques aux versions actuellement installées dans `.venv`.
- **Origine :** `is_synthetic_trained: True` (`MAE test = 0.2783 °C`, `RMSE test = 0.5006 °C`, `R² test = 0.6421`).

### 1.2 Modèle Django `Measurement` et données en base
- **Champs de [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py#L56-L86) :** `id`, `refrigerator` (`ForeignKey(Refrigerator, on_delete=PROTECT)`), `sensor` (`ForeignKey(Sensor, null=True)`), `temperature` (`FloatField`), `humidity` (`FloatField`), `recorded_at` (`DateTimeField(auto_now_add=True, db_index=True)`).
- **Index disponible :** `idx_meas_fridge_recorded` sur `["refrigerator", "-recorded_at"]` (optimisé pour récupérer les dernières mesures d'un réfrigérateur).
- **Requête recommandée :**
  `Measurement.objects.filter(refrigerator=refrigerator, recorded_at__gte=cutoff).order_by("recorded_at", "id")`
  *(ou depuis `latest.recorded_at - timedelta(minutes=16)` jusqu'à `latest.recorded_at`)*.
- **Données actuelles dans [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) :**
  - Seulement `2` mesures pour `FRIGO-01` / `esp8266-001` :
    - `id=1` : `24.5 °C`, `54.0 %`, `2026-11-12 09:05:29.663331`
    - `id=2` : `23.5 °C`, `55.0 %`, `2026-11-12 09:09:39.210685`

### 1.3 Point d'intégration API et Dashboard
- Dans [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L241-L320) (`DashboardAPIView.get`), le champ `"prediction_15m": None` existe déjà (ligne `264` si aucun réfrigérateur, ligne `319` sinon) et `latest` est déjà récupéré (ligne `268`).
- Dans [DHT/static/DHT/js/dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js#L218-L231), le frontend gère déjà `prediction_15m === null` (affichage neutre « Non disponible ») et un nombre flottant (`Number(data.prediction_15m).toFixed(1) + " °C"`).

---

## 2. Compatibilité modèle / Django

| Élément | Dans `DHT/ml_features.py` (entraînement) | Dans `Measurement` (Django) | Compatibilité & adaptation requise |
| --- | --- | --- | --- |
| Température | `Temperature` (`float`) | `temperature` (`FloatField`) | **Directe** |
| Humidité | `Humidity` (`float`) | `humidity` (`FloatField`) | **Directe** |
| Horodatage | `Timestamp` (naïf, pas fixe `60 s`) | `recorded_at` (`DateTimeField`, UTC, irrégulier possible) | **Compatible** après mapping `Timestamp=recorded_at` et alignement strict sans interpolation |
| 17 features | `compute_causal_features(df)` | Reconstruites sur les `16` créneaux `[t-15..t]` | **Reproductible à l'identique** si 16 points réels alignés à 1 min |
| Cible / futur | `shift(-15)` (entraînement uniquement) | Non utilisée en inférence | **Aucune fuite possible** (inférence uniquement sur `<= t_latest`) |

**Nombre minimal de mesures nécessaires :** pour calculer `temp_lag_15`, `hum_lag_15` et `rolling(window=16)`, il faut **16 créneaux d'une minute** couvrant `[t_latest - 15 min, t_latest]` (soit au moins **16 mesures réelles** espacées d'environ 1 minute, ou au moins 1 mesure réelle dans chacun des 16 créneaux si la fréquence d'envoi est plus rapide).

---

## 3. Problèmes détectés et cas limites

1. **Timestamps irréguliers sans interpolation artificielle :**
   - `DHT/ml_features.py` suppose un pas exact de `60 s` entre lignes consécutives (`shift(1)`, `shift(5)`, `shift(10)`, `shift(15)`).
   - Un capteur ESP8266 réel peut envoyer toutes les `59 s`, `62 s` ou `30 s`, ou subir des coupures réseau.
   - **Solution sans inventer ni interpoler de données :** pour chaque décalage `k ∈ {0, 1, ..., 15}` minutes avant `t_latest`, rechercher une mesure réelle dans `[t_latest - k min - tolérance, t_latest - k min + tolérance]` (ex. tolérance `±25 s` ou `±30 s`, en prenant la mesure la plus proche). Si **un seul créneau** n'a aucune mesure réelle dans cette tolérance → retourner **`None`** (historique incomplet / trop irrégulier).
2. **Détection des mesures trop anciennes :**
   - Les `2` mesures actuelles datent du `12/11/2026`. Prédire `t + 15 min` sur des données vieilles de plusieurs jours ou heures n'a aucun sens.
   - **Règle requise :** si `(timezone.now() - latest.recorded_at) > MAX_MEASUREMENT_AGE` (ex. `5 minutes` = `300 s`), retourner **`None`**.
3. **Comportement avec les 2 mesures actuelles :**
   - Avec `2` mesures espacées de `4 min 10 s` datant du `12/11/2026`, la fraîcheur échoue ET 14 créneaux sur 16 sont vides → `prediction_15m` reste strictement **`None` (`null`)**.
4. **Fuseau horaire (`hour`, `minute`) :**
   - Le CSV utilisait des dates naïves (`2026-01-01 00:00:00`) ; Django stocke en `UTC` (`USE_TZ=True`). Lors de l'inférence, convertir `recorded_at` dans le fuseau configuré (`timezone.localtime` ou UTC de manière cohérente) avant `compute_causal_features` afin d'éviter toute erreur pandas entre datetime aware et naive.
5. **Performance et résilience de `GET /api/dashboard/` :**
   - Ne jamais recharger `rf_temp_15m.joblib` (`1.61 Mo`) à chaque requête HTTP (utiliser un cache module paresseux).
   - Ne jamais laisser une exception `joblib`, `pandas`, `scikit-learn` ou d'I/O casser `DashboardAPIView` : capturer, journaliser (`logger.warning`), et retourner `None`.

---

## 4. Architecture d'intégration proposée

### Futur module `DHT/ml_service.py` (à créer lors de la prochaine tâche)
1. **`load_prediction_artifact()`** :
   - Charge paresseusement `DHT/ml/rf_temp_15m.joblib` (chemin configurable via `settings.ML_MODEL_PATH`, avec repli sur `BASE_DIR / "DHT" / "ml" / "rf_temp_15m.joblib"`).
   - Valide la présence de `"model"` et de `"feature_names"` identiques à `DHT.ml_features.FEATURE_NAMES`.
   - Met en cache en mémoire (et gère proprement `FileNotFoundError` ou fichier invalide en retournant `None`).
2. **`_align_recent_measurements(refrigerator, now=None, max_age_seconds=300, tolerance_seconds=30)`** :
   - Récupère la dernière mesure du réfrigérateur (ou réutilise `latest` déjà chargée dans `DashboardAPIView`).
   - Vérifie la fraîcheur (`now - latest.recorded_at <= max_age_seconds`).
   - Charge les mesures réelles dans `[latest.recorded_at - 16 min, latest.recorded_at]` triées par `recorded_at`.
   - Pour chaque `k` de `15` down to `0`, sélectionne la mesure réelle la plus proche de `latest.recorded_at - timedelta(minutes=k)` dans `±tolerance_seconds` (sans jamais utiliser la même mesure pour deux créneaux distincts si les tolérances se touchent, en utilisant `tolerance_seconds <= 29`).
   - Si moins de `16` créneaux sont couverts → retourne `None`.
3. **`predict_temperature_15m(refrigerator, latest_measurement=None, now=None)`** :
   - Charge l'artefact ; aligne les 16 points réels ; appelle `compute_causal_features(df)` de [DHT/ml_features.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features.py) ; extrait la dernière ligne (`iloc[[-1]][feature_names]`) ; exécute `model.predict(...)` ; retourne `round(float(pred[0]), 2)`.
   - Retourne `None` pour tout cas invalide ou erreur.

### Point d'appel dans `DashboardAPIView.get()` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L319))
- Remplacer uniquement `"prediction_15m": None` par :
  `"prediction_15m": predict_temperature_15m(refrigerator, latest_measurement=latest) if latest is not None else None`
- Format de retour JSON conservé : `float` (ex. `4.85`) ou `null`. *(Côté UI, `dashboard.js` l'affiche déjà automatiquement ; on pourra simplement préciser « Estimation expérimentale (modèle synthétique) » dans le texte descriptif.)*

---

## 5. Tests nécessaires à prévoir

1. **Modèle absent :** `ML_MODEL_PATH` vers un fichier inexistant → `predict_temperature_15m` retourne `None` et `GET /api/dashboard/` retourne `200` avec `prediction_15m: null`.
2. **Erreur de chargement ou de prédiction :** fichier `.joblib` corrompu ou `model.predict` levant une exception → aucune erreur HTTP, `prediction_15m: null`.
3. **Historique insuffisant :** `0`, `2` (cas actuel) ou `10` mesures → retourne `None`.
4. **Historique irrégulier (trou > tolérance) :** 16 mesures mais un trou de 3 minutes au milieu → aucune interpolation artificielle, retourne `None`.
5. **Données trop anciennes :** 16 mesures régulières espacées de 1 min mais datées d'il y a 20 minutes → retourne `None`.
6. **Modèle disponible + 16 mesures récentes régulières :** retourne une prédiction `float` valide, et les 17 features transmises au modèle sont exactement dans l'ordre `FEATURE_NAMES` et identiques au calcul de `build_training_dataframe()`.
7. **Réponse JSON `GET /api/dashboard/` :** vérifie `prediction_15m: null` avec l'historique insuffisant et `prediction_15m: <float>` avec 16 mesures récentes à 1 min.

---

## 6. Ordre des modifications futures

1. Créer `DHT/ml_service.py` (chargement caché du `.joblib`, alignement strict sans interpolation, appel à `compute_causal_features`, garde-fous).
2. Ajouter éventuellement `ML_MODEL_PATH` (optionnel) dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py) pour faciliter les tests avec `override_settings`.
3. Brancher `predict_temperature_15m(...)` dans `DashboardAPIView.get()` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py)).
4. Mettre à jour si besoin le libellé d'avertissement expérimental dans [DHT/static/DHT/js/dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js) (mention modèle synthétique).
5. Ajouter les tests unitaires dédiés dans [DHT/tests.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py) et exécuter `py_compile`, `manage.py check` et `manage.py test DHT -v 2`.
