# RESULTATS_IA_C1 — Réentraînement et évaluation du modèle IA multi-fréquences C1

Rapport d'entraînement et d'évaluation du modèle unique `RandomForestRegressor` (protocole **C1**) prédisant la température à exactement `+15 minutes` pour les fréquences `1`, `5`, `10` et `20 minutes`, avec une fréquence par défaut configurée pour le projet à `20 minutes`.

> **Périmètre :** entraînement hors-ligne uniquement. L'ancien artefact [rf_temp_15m.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m.joblib) n'a pas été écrasé, aucune intégration Django (`DHT/api.py`, dashboard, `settings.py`) n'a été réalisée, aucun seuil arbitraire d'obsolescence n'a été ajouté, et [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) ainsi que `cold_chain (1).csv` sont intacts.

---

## 1. Livrables créés et versions des dépendances

- **[DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py)** : construction stricte des `9` variables causales C1 à partir des seules colonnes autorisées (`Timestamp`, `Temperature`, `Humidity`) sans interpolation.
- **[DHT/ml_train_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train_c1.py)** : découpage corrigé anti-fuite, pondération `sample_weight` sur Train, sélection d'hyperparamètres sur Validation, évaluation unique sur Test et export `joblib`.
- **[DHT/ml/rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib)** : nouvel artefact temporaire (`1 867 705` octets ≈ `1.78 Mo`).

**Versions enregistrées dans l'artefact :**
- `scikit-learn` : `1.10.0`
- `pandas` : `3.1.2`
- `numpy` : `2.5.5`
- `joblib` : `1.6.0`

**Variables d'entrée (ordre exact conservé dans `feature_names`) :**
`temperature_t`, `humidity_t`, `hour`, `minute`, `dt_minutes`, `temp_delta`, `hum_delta`, `temp_rate_per_min`, `hum_rate_per_min`.
*(Colonnes exclues : `Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status`.)*

---

## 2. Découpage temporel corrigé et pondération Train

Source : `C:\Users\pc\Downloads\cold_chain (1).csv` (`43 200` lignes brutes → `58 297` échantillons C1 utilisables sur `1 / 5 / 10 / 20 min`, dont `189` exclus dans les deux zones tampons).

| Ensemble | Plage `Timestamp` ($t$) | Plage observations brutes (`prev_ts` → `target_ts`) | Total | `1 min` | `5 min` | `10 min` | `20 min` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Train** | `01/01 00:01` → `21/01 23:59` | `01/01 00:00` → `22/01 00:14` | `40 820` | `30 239` | `6 047` | `3 023` | `1 511` |
| **Validation** | `22/01 01:10` → `26/01 12:00` | `22/01 01:00` → `26/01 12:15` | `8 657` | `6 411` | `1 283` | `642` | `321` |
| **Test** | `26/01 13:11` → `30/01 23:44` | `26/01 13:00` → `30/01 23:59` | `8 631` | `6 394` | `1 278` | `639` | `320` |

- **Séparations strictes entre observations brutes :** `46 min` (Train → Validation), `45 min` (Validation → Test), `6 526 min` (Train → Test), `0` intersection brute.
- **Pondération `sample_weight` calculée sur Train uniquement (`25 %` par fréquence) :**
  - `1 min` : `0.337478` (`30 239` lignes → `25.00 %`)
  - `5 min` : `1.687614` (`6 047` lignes → `25.00 %`)
  - `10 min` : `3.375786` (`3 023` lignes → `25.00 %`)
  - `20 min` : `6.753805` (`1 511` lignes → `25.00 %`)

---

## 3. Sélection des hyperparamètres sur Validation uniquement

Critère de sélection : **MAE macro-moyenne sur Validation** (moyenne équilibrée des `4` fréquences, `random_state=42`).

| Configuration | Macro MAE | Macro RMSE | Macro R² | `1 min` MAE | `5 min` MAE | `10 min` MAE | `20 min` MAE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **`n_estimators=100, max_depth=10, min_samples_leaf=10`** *(retenu)* | **`0.3509`** | **`0.6371`** | **`0.7172`** | `0.3215` | `0.3323` | `0.3441` | **`0.4058`** |
| `n_estimators=150, max_depth=12, min_samples_leaf=5` | `0.3563` | `0.6458` | `0.7088` | `0.3230` | `0.3345` | `0.3466` | `0.4209` |
| `n_estimators=200, max_depth=12, min_samples_leaf=8` | `0.3570` | `0.6454` | `0.7096` | `0.3249` | `0.3359` | `0.3502` | `0.4168` |
| `n_estimators=150, max_depth=14, min_samples_leaf=5` | `0.3610` | `0.6503` | `0.7045` | `0.3266` | `0.3363` | `0.3514` | `0.4298` |
| `n_estimators=200, max_depth=16, min_samples_leaf=3` | `0.3619` | `0.6515` | `0.7034` | `0.3275` | `0.3363` | `0.3524` | `0.4315` |

**Hyperparamètres retenus :** `n_estimators=100`, `max_depth=10`, `min_samples_leaf=10`, `random_state=42`, `n_jobs=-1`.

---

## 4. Évaluation finale sur Test (évalué une seule fois)

### 4.1 Résultats séparés par fréquence sur Test vs Persistance ($\hat{T}(t+15) = T_t$)

| Fréquence | Lignes Test | RF C1 MAE (°C) | RF C1 RMSE (°C) | RF C1 R² | Persistance MAE (°C) | Réduction MAE | Gain MAE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **1 min** | `6 394` | **`0.2762`** | `0.4935` | `0.6524` | `0.7544` | `-0.4782 °C` | **`-63.39 %`** |
| **5 min** | `1 278` | **`0.2903`** | `0.5231` | `0.6103` | `0.7526` | `-0.4623 °C` | **`-61.43 %`** |
| **10 min** | `639` | **`0.3034`** | `0.5514` | `0.5736` | `0.7539` | `-0.4505 °C` | **`-59.76 %`** |
| **20 min (défaut)** | `320` | **`0.3615`** | `0.6218` | `0.4522` | `0.7286` | `-0.3671 °C` | **`-50.38 %`** |

### 4.2 Résultats globaux sur Train, Validation et Test

| Ensemble | Vue | RF C1 MAE | RF C1 RMSE | RF C1 R² | Persistance MAE | Persistance RMSE | Persistance R² |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Train (`40 820`)** | Macro (25 %/fréq.) | `0.2717` | `0.4954` | `0.7580` | `0.7908` | `0.9869` | `0.0420` |
| **Train (`40 820`)** | Poolé global | `0.2822` | `0.5240` | `0.7302` | `0.7891` | `0.9853` | `0.0463` |
| **Validation (`8 657`)** | Macro (25 %/fréq.) | `0.3509` | `0.6371` | `0.7172` | `0.7677` | `0.9449` | `0.3819` |
| **Validation (`8 657`)** | Poolé global | `0.3279` | `0.6047` | `0.7484` | `0.7673` | `0.9468` | `0.3831` |
| **Test (`8 631`)** | Macro (25 %/fréq.) | **`0.3079`** | **`0.5474`** | **`0.5721`** | `0.7474` | `0.9183` | `-0.1955` |
| **Test (`8 631`)** | Poolé global | **`0.2835`** | **`0.5077`** | **`0.6328`** | `0.7532` | `0.9234` | `-0.2145` |

**Impact de la pondération :** à `20 min`, la `MAE` sur Test s'améliore de `0.3880 °C` (pooling brut dans l'audit) à **`0.3615 °C`** (`R²` passe de `0.3842` à `0.4522`), tout en conservant d'excellentes performances à `1`, `5` et `10 min`.

---

## 5. Vérifications techniques

1. **Rechargement et reproductibilité :** chargement de `DHT/ml/rf_temp_15m_c1.joblib` vérifié (`np.allclose` exact sur `50` échantillons Test avant/après sauvegarde, ordre des `9` features confirmé).
2. **Ancien modèle préservé :** [rf_temp_15m.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m.joblib) intact (`1 686 798` octets).
3. **Projet et données intacts :** aucune intégration Django, aucune migration, [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) et `cold_chain (1).csv` inchangés.
