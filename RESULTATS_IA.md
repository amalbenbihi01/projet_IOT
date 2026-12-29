# RESULTATS_IA — Entraînement et évaluation du modèle RandomForestRegressor (+15 min)

Rapport d'entraînement et d'évaluation du modèle de prédiction de température à 15 minutes pour le projet **Cold Chain Monitoring**, réalisé conformément à [PLAN_TECHNIQUE_IA.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/PLAN_TECHNIQUE_IA.md).

> **Périmètre :** entraînement hors-ligne uniquement. Le modèle n'est pas encore branché dans l'API Django ni dans le dashboard, le fichier CSV source n'a pas été modifié et [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) est intacte.

---

## 1. Environnement et dépendances installées

Exécuté dans `.venv` (`Python 3.14.0`) :
- `pandas==3.1.2`
- `scikit-learn==1.10.0`
- `joblib==1.6.0`
*(avec leurs dépendances transitives : `numpy==2.5.5`, `scipy==1.18.1`, `python-dateutil==4.0.0`, `narwhals==2.31.0`, `threadpoolctl==3.8.0`, `cloudpickle==3.1.3`), enregistrées dans [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt).*

---

## 2. Code et artefact produits

- **[DHT/ml_features.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features.py)** : calcul strictement causal (`≤ t`) des `17` variables d'entrée autorisées et construction de la cible `target_temp_15m = Temperature(t + 15 min)`.
- **[DHT/ml_train.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train.py)** : séparation chronologique `70 / 15 / 15` avec zones tampons de `30` minutes, comparaison d'hyperparamètres sur Validation, évaluation vs baseline de persistance, export `joblib` et test de rechargement.
- **[DHT/ml/rf_temp_15m.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m.joblib)** : artefact sauvegardé (`1 686 798` octets ≈ `1.61 Mo`) contenant le modèle entraîné et toutes ses métadonnées.

### Variables d'entrée utilisées (17 features) et exclusions
- **Utilisées :** `temperature_t`, `humidity_t`, `hour`, `minute`, `temp_lag_1`, `temp_lag_5`, `temp_lag_10`, `temp_lag_15`, `hum_lag_5`, `hum_lag_15`, `temp_diff_5`, `temp_diff_15`, `hum_diff_5`, `temp_mean_15`, `temp_std_15`, `temp_min_15`, `temp_max_15`.
- **Exclues :** `Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status`.

---

## 3. Découpage chronologique des données

Source : `C:\Users\pc\Downloads\cold_chain (1).csv` (`43 200` lignes brutes → `43 170` échantillons complets après retrait des `15` premières lignes et des `15` dernières sans cible).

| Jeu | Lignes | Début | Fin | Remarque |
| --- | --- | --- | --- | --- |
| **Train (70 %)** | `30 218` | `2026-01-01 00:15:00` | `2026-01-21 23:52:00` | Apprentissage des arbres |
| *Zone tampon 1* | `30` | `2026-01-21 23:53:00` | `2026-01-22 00:22:00` | Isolation `15 min` fenêtre + `15 min` cible |
| **Validation (15 %)** | `6 475` | `2026-01-22 00:23:00` | `2026-01-26 12:17:00` | Sélection des hyperparamètres |
| *Zone tampon 2* | `30` | `2026-01-26 12:18:00` | `2026-01-26 12:47:00` | Isolation `15 min` fenêtre + `15 min` cible |
| **Test (15 %)** | `6 417` | `2026-01-26 12:48:00` | `2026-01-30 23:44:00` | Évaluation finale impartiale |

---

## 4. Sélection sur Validation et métriques finales

### 4.1 Essais d'hyperparamètres sur Validation (`random_state=42`)

| Configuration | Validation MAE (°C) | Validation RMSE (°C) | Validation R² |
| --- | --- | --- | --- |
| **`n_estimators=100, max_depth=10, min_samples_leaf=10`** *(retenu)* | **`0.3179`** | **`0.5976`** | **`0.7529`** |
| `n_estimators=100, max_depth=14, min_samples_leaf=5` | `0.3213` | `0.6016` | `0.7495` |
| `n_estimators=150, max_depth=16, min_samples_leaf=3` | `0.3242` | `0.6065` | `0.7455` |

### 4.2 Comparaison RandomForestRegressor vs Baseline de persistance ($\hat{T}(t+15) = T(t)$)

| Sous-ensemble | Modèle | MAE (°C) | RMSE (°C) | R² |
| --- | --- | --- | --- | --- |
| **Train** | `RandomForestRegressor` | `0.2608` | `0.4885` | `0.7656` |
| **Validation** | `RandomForestRegressor` | **`0.3179`** | **`0.5976`** | **`0.7529`** |
| **Validation** | Baseline Persistance | `0.7665` | `0.9460` | `0.3807` |
| **Test** | `RandomForestRegressor` | **`0.2783`** | **`0.5006`** | **`0.6421`** |
| **Test** | Baseline Persistance | `0.7563` | `0.9266` | `-0.2262` |

**Observation :** sur le jeu de Test indépendant, le modèle `RandomForestRegressor` réduit l'erreur absolue moyenne (`MAE`) de **`0.7563 °C` à `0.2783 °C`** (`-63.2 %` par rapport à la persistance) et le `RMSE` de `0.9266 °C` à `0.5006 °C`.

---

## 5. Vérifications et limites

1. **Anti-fuite de données :** séparation chronologique stricte avec tampons de `30` minutes vérifiée (`train_max < val_min` et `val_max < test_min`), features exclusivement causales (`≤ t`), aucune des 4 colonnes absentes de Django n'est utilisée.
2. **Rechargement et reproductibilité :** `joblib.load("DHT/ml/rf_temp_15m.joblib")` vérifié (`np.allclose` validé entre les prédictions avant et après sauvegarde), `random_state=42` fixé.
3. **Intégrité du projet :** `cold_chain (1).csv` intact, [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) intacte (`2` mesures), aucune migration créée, `manage.py check` sans erreur, dashboard et API non modifiés.
4. **Rappel des limites :** ces métriques portent sur un dataset synthétique (sans excursions `< 2 °C`, et sans les capteurs `Door_Status`/`Power_Status`/`Compressor`/`Ambient_Temp` absents de Django). Le modèle reste expérimental et devra être évalué sur des mesures réelles lorsque le flux capteur continu sera en place.
