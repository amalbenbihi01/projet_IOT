# AUDIT_IA — Audit et préparation de la prédiction IA à 15 minutes

Audit réalisé dans `C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp` sans installer de dépendances, sans modifier aucun fichier existant, sans migration et sans toucher aux données de `db.sqlite3`.

---

## 1. Exigences du cahier des charges (volet IA)

D'après le cahier des charges du projet **Cold Chain Monitoring** :
- **Objectif IA :** prédire la température d'un réfrigérateur **15 minutes à l'avance** (`t + 15 min`) afin d'anticiper une sortie de la plage `2–8 °C`.
- **Algorithme prévu :** **Random Forest** (`RandomForestRegressor` de `scikit-learn`).
- **Préparation du dataset initial :** dataset synthétique de **43 200 lignes** préparé sous **Google Colab** (avec `Python` / `Pandas`).
- **Intégration finale :** exposition via le backend Django dans `GET /api/dashboard/` (champ `prediction_15m`) et affichage sur le dashboard web, sans afficher de prédiction fictive lorsqu'aucun modèle valide ou historique suffisant n'est disponible.

---

## 2. État des données existantes (`db.sqlite3`)

### 2.1 Schéma disponible (`DHT/models.py`)
Les mesures sont stockées dans la table `DHT_measurement` (modèle `Measurement`) avec les champs suivants :
- `id` (PK)
- `refrigerator_id` (FK vers `Refrigerator`, qui porte `min_temp=2.0`, `max_temp=8.0`)
- `sensor_id` (FK nullable vers `Sensor`, `device_uid="esp8266-001"`)
- `temperature` (`FloatField`, en °C)
- `humidity` (`FloatField`, en %)
- `recorded_at` (`DateTimeField`, indexé avec `(refrigerator, -recorded_at)`)

### 2.2 Données réellement présentes en base
L'inspection en lecture seule de [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) montre :
- **Nombre total de mesures :** `2` mesures pour `FRIGO-01` / `esp8266-001` :
  - `id=1` : `24.5 °C`, `54.0 %`, `2026-11-12 09:05:29.663331`
  - `id=2` : `23.5 °C`, `55.0 %`, `2026-11-12 09:09:39.210685`
- **Fréquence d'enregistrement constatée :** irrégulière (un seul intervalle historique de `4 min 10 s`, aucune mesure récente).
- **Réutilisation des données réelles :**
  - Les `2` mesures actuelles sont **insuffisantes** pour entraîner un modèle ou calculer des variables temporelles glissantes sur 15 minutes.
  - En revanche, la structure de `Measurement` (`temperature`, `humidity`, `recorded_at`, `refrigerator`) est déjà exploitable ultérieurement pour alimenter l'inférence temps réel dès qu'un flux continu de mesures arrivera (ESP8266 ou simulateur), et pour ré-entraîner ou affiner le modèle une fois un historique réel conséquent collecté.

### 2.3 Dépendances Python actuelles
La vérification de `.venv` (`pip list`) confirme que **`pandas`**, **`scikit-learn`**, **`numpy`** et **`joblib`** ne sont **pas encore installés** dans l'environnement virtuel ni listés dans [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt).

---

## 3. État du dataset synthétique (43 200 lignes)

- **Présence dans le projet :** **Absent.** La recherche dans l'ensemble du workspace confirme qu'il n'existe actuellement aucun fichier `.csv`, `.xlsx`, `.parquet`, `.ipynb`, `.pkl`, `.joblib` ou `.json` de dataset ou de modèle entraîné.
- **Structure et colonnes :** non inspectables à ce stade puisque le fichier n'est pas encore présent dans le dépôt.
- **Compatibilité requise avec le capteur DHT11 (`Measurement`) :**
  - Pour que le modèle entraîné sur le dataset Google Colab soit directement utilisable sur les données réelles du capteur DHT11 et de `Measurement`, le dataset CSV devra fournir au minimum des colonnes alignées sur ce que produit le capteur :
    - Un horodatage (ex. `recorded_at` ou `timestamp`) à pas régulier *(remarque : `43 200` lignes correspond arithmétiquement à 30 jours à raison de 1 mesure/minute : `30 × 24 × 60 = 43 200`)* ;
    - `temperature` (en °C, flottant) ;
    - `humidity` (en %, flottant).
  - Il ne faut **pas** utiliser en entrée d'entraînement des variables indisponibles en temps réel lors de l'inférence ESP8266/Django (ex. état futur ou étiquettes manuelles absentes de `Measurement`).

---

## 4. Approche Random Forest proposée

### 4.1 Formulation du problème
Problème de **régression supervisée** sur série temporelle avec `sklearn.ensemble.RandomForestRegressor`, visant à prédire :

$$\hat{y}_t = \widehat{T}(t + 15\text{ min})$$

### 4.2 Variables d'entrée (features) calculables depuis `Measurement`
À partir d'une fenêtre historique récente sur un réfrigérateur donné (rééchantillonnée à un pas fixe, ex. `1 minute`) :
- **Mesure courante à l'instant $t$ :** `temperature_t`, `humidity_t`.
- **Décalages temporels (lags) :** température et humidité passées, par ex. `temp_lag_1m`, `temp_lag_5m`, `temp_lag_10m`, `temp_lag_15m`, `hum_lag_5m`, `hum_lag_15m`.
- **Dynamique / tendance récente :**
  - Variations : `temp_diff_5m = T(t) - T(t - 5m)`, `temp_diff_15m = T(t) - T(t - 15m)`.
  - Statistiques glissantes (sur 15 min) : `temp_roll_mean_15m`, `temp_roll_std_15m`, `temp_roll_min_15m`, `temp_roll_max_15m`.
- **Contexte temporel :** `hour` (0–23) et `minute` (0–59) issus de `recorded_at`.

### 4.3 Variable cible (target)
- `target_temp_15m = temperature(t + 15 min)` (construite par décalage temporel `shift(-15)` sur le pas de 1 minute lors de la préparation du dataset).

### 4.4 Préparation des données, entraînement et validation
1. **Nettoyage & tri :** tri chronologique strict, suppression/filtrage des doublons ou valeurs aberrantes capteur (DHT11 : hors `[-20, 60] °C` ou `[0, 100] %`).
2. **Alignement temporel :** rééchantillonnage sur grille régulière (ex. `1 min`) par réfrigérateur avant création des lags et de la cible `t + 15 min`, puis suppression des lignes contenant des `NaN` aux bornes.
3. **Découpage train/test chronologique :** séparation stricte par ordre temporel (ex. 80 % début de série pour l'entraînement, 20 % fin de série pour le test — **sans mélange aléatoire** afin d'éviter la fuite de données futures), avec validation croisée temporelle (`TimeSeriesSplit`) si besoin.
4. **Métriques d'évaluation :** `MAE` (erreur moyenne en °C, critère principal métier pour une plage `2–8 °C`), `RMSE` et `R²`.
5. **Export du modèle :** sauvegarde via `joblib` d'un dictionnaire ou `Pipeline` contenant le modèle entraîné, la liste ordonnée des features et les métadonnées (pas temporel, fenêtre minimale requise, date/métriques d'entraînement).

### 4.5 Intégration future dans `GET /api/dashboard/`
- État actuel vérifié : [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L308) renvoie déjà `"prediction_15m": None`, et [DHT/static/DHT/js/dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js#L180-L192) affiche un état neutre lorsque `prediction_15m` vaut `null` et formate automatiquement une valeur numérique `Number(data.prediction_15m).toFixed(1) + " °C"` dès qu'elle est fournie.
- Un futur service dédié (ex. `DHT/ml_service.py`) calculera la prédiction **uniquement** si :
  1. Le fichier modèle `.joblib` existe et est compatible avec la version de `scikit-learn` installée ;
  2. Le réfrigérateur dispose d'une mesure récente (âge ≤ seuil de fraîcheur) et d'un nombre minimal de mesures dans la fenêtre historique (ex. 15–20 dernières minutes).
- Dans tout autre cas (modèle absent, historique trop court ou mesures obsolètes), `prediction_15m` doit continuer à retourner `None` (`null` JSON).

---

## 5. Limites et risques identifiés

1. **Absence actuelle du dataset et du modèle :** aucun dataset de 43 200 lignes ni modèle entraîné n'est présent dans le projet ; rien ne doit être inventé côté prédiction tant que ces artefacts ne sont pas fournis ou générés.
2. **Volume insuffisant de mesures réelles :** avec `2` mesures datant du `12/11/2026`, aucune prédiction fiable ne peut être calculée sur les données actuelles de `db.sqlite3`.
3. **Décalage entre données synthétiques et données réelles (*domain shift*) :** si la dynamique thermique (inertie du réfrigérateur, cycles du compresseur, fréquence d'envoi de l'ESP8266) diffère entre le dataset synthétique Colab et le montage physique réel, la précision de la prédiction baissera ; il faudra documenter les hypothèses du générateur et prévoir un ré-entraînement sur mesures réelles une fois collectées.
4. **Incompatibilité de version `scikit-learn` / `joblib` :** un modèle entraîné sur Google Colab avec une version différente de `scikit-learn` peut échouer ou avertir au chargement dans `.venv` / PythonAnywhere ; il faut soit fixer les versions, soit exécuter le script d'entraînement directement dans l'environnement cible à partir du dataset CSV.
5. **Performance & mémoire sur PythonAnywhere :** éviter de recharger le `.joblib` à chaque requête HTTP `GET /api/dashboard/` (mise en cache en mémoire au niveau du module) et limiter la taille de la requête ORM aux dernières minutes nécessaires.

---

## 6. Plan de développement proposé (découpé en tâches)

1. **TASK 07.2 — Intégration du dataset initial et des dépendances ML :**
   - Ajouter le dataset CSV (issu de Google Colab) ou valider son format/colonnes (`timestamp`, `temperature`, `humidity`), installer `pandas`, `scikit-learn`, `joblib` dans `.venv` et mettre à jour `requirements.txt`.
2. **TASK 07.3 — Script/Module de préparation des features et entraînement Random Forest :**
   - Implémenter le pipeline reproductible (alignement temporel, features de lags/tendance, split chronologique 80/20, calcul `MAE`/`RMSE`/`R²`, export `.joblib` avec métadonnées).
3. **TASK 07.4 — Service d'inférence Django et branchement dans `GET /api/dashboard/` :**
   - Créer `DHT/ml_service.py` avec garde-fous stricts (présence modèle, fraîcheur et suffisance de l'historique → sinon `None`) et alimenter `prediction_15m` dans `DashboardAPIView`.
4. **TASK 07.5 — Tests unitaires ML et non-régression dashboard :**
   - Tester l'inférence avec historique suffisant, le retour `None` avec historique vide/insuffisant/obsolète ou modèle absent, et vérifier l'affichage sur le dashboard sans régression des 42 tests existants.
