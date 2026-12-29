# AUDIT_FINAL_IA_C1 — Audit technique en lecture seule du modèle IA C1

Audit technique indépendant en lecture seule du réentraînement **C1 multi-fréquences** effectué dans [DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py), [DHT/ml_train_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train_c1.py), [DHT/ml/rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib), [CORRECTION_SPLIT_TEMPOREL_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/CORRECTION_SPLIT_TEMPOREL_C1.md) et [RESULTATS_IA_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/RESULTATS_IA_C1.md).

> **Restrictions respectées :** aucun fichier existant modifié, aucun réentraînement relancé, aucune modification du CSV, de [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3), de l'API, du dashboard ou des migrations, aucun commit/push.

---

## 1. Tableau récapitulatif des 12 vérifications

| N° | Point audité | Résultat du contrôle indépendant | Écart | Statut |
| --- | --- | --- | --- | --- |
| 1 | 9 variables C1, ordre et formules exactes | Ordre exact (`temperature_t` .. `hum_rate_per_min`), équivalence vectorisé / paire (`np.allclose`) vérifiée sur chaque fréquence | Aucun | **VALIDÉ** |
| 2 | Observations réelles `t - F`, `t`, `t + 15 min` | `t - prev_ts == F` et `target_ts - t == 15 min` vérifiés sur 100 % des `58 297` lignes ; valeurs exactes identiques au CSV | Aucun | **VALIDÉ** |
| 3 | Zéro interpolation & zéro fuite future | Sélection `iloc[::F]`, colonnes futures exclues (`Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status` absentes), causalité `<= t` | Aucun | **VALIDÉ** |
| 4 | Frontières & non-chevauchement des intervalles bruts | Intersections `Train∩Val`, `Val∩Test`, `Train∩Test` toutes vides (`0`) ; écarts bruts `46 min`, `45 min`, `6 526 min` (`> 35 min`) | Aucun | **VALIDÉ** |
| 5 | Recalcul des effectifs par fréquence et ensemble | Train `40 820`, Validation `8 657`, Test `8 631` (voir détail § 3) ; tous égaux au rapport | Aucun | **VALIDÉ** |
| 6 | Pondération `sample_weight` sur Train (`25 %`/fréq.) | Calculée uniquement sur Train : `25.0000 %` exact par fréquence | Aucun | **VALIDÉ** |
| 7 | Sélection des hyperparamètres sur Validation uniquement | Boucle `candidate_configs` exécutée exclusivement sur `X_val` (`macro_mae`), gagnant `100 / 10 / 10` (`0.3509`) conforme à l'artefact | Aucun | **VALIDÉ** |
| 8 | Indépendance stricte du jeu de Test | `X_test` jamais utilisé dans la boucle de sélection ; évalué une seule fois après figement de `best_model` | Aucun | **VALIDÉ** |
| 9 | Recalcul MAE, RMSE, R² et comparaison au rapport | Toutes les métriques recalculées (`Train`, `Val`, `Test` par fréquence, macro et poolé) coïncident exactement à 4 décimales | Aucun | **VALIDÉ** |
| 10 | Comparaison avec la persistance ($\hat{T}(t+15)=T_t$) | Gain vérifié sur les 4 fréquences Test (`-63.39 %` à `-50.38 %`) | Aucun | **VALIDÉ** |
| 11 | Rechargement artefact, métadonnées et reproductibilité | `9` features, `[1, 5, 10, 20]`, défaut `20`, versions identiques à `.venv`, écart max entre 2 chargements `3.553e-15` (`np.allclose`) | Aucun | **VALIDÉ** |
| 12 | Intégrité ancien artefact, CSV et `db.sqlite3` | `rf_temp_15m.joblib` (`1 686 798 B`), `cold_chain (1).csv` (`1 887 687 B`), `DHT_measurement` (`2` lignes) intacts | Aucun | **VALIDÉ** |

---

## 2. Vérification des 9 variables, des observations réelles et des frontières

### 2.1 Variables et causalité
- **Ordre exact dans `DHT/ml_features_c1.py` et dans `rf_temp_15m_c1.joblib` :**
  `['temperature_t', 'humidity_t', 'hour', 'minute', 'dt_minutes', 'temp_delta', 'hum_delta', 'temp_rate_per_min', 'hum_rate_per_min']`.
- **Équivalence des deux implémentations :** `compute_c1_features_from_pair(...)` produit exactement le même vecteur (`np.allclose`) que le pipeline vectorisé `build_frequency_samples(...)` testé sur `5` lignes réparties dans chaque fréquence.
- **Vérification brute :** pour 100 % des `58 297` échantillons C1 extraits de `cold_chain (1).csv`, `Timestamp - prev_ts == F * 60 s`, `target_ts - Timestamp == 15 * 60 s`, `dt_minutes == F`, et les valeurs de `temperature_t`, `humidity_t` et `target_temp_15m` correspondent exactement aux lignes brutes du CSV sans aucune interpolation.

### 2.2 Frontières et preuves brutes recalculées

| Ensemble | Plage `Timestamp` ($t$) | Plage brute (`prev_ts` → `target_ts`) | Écart brut au bloc suivant | Intersection brute |
| --- | --- | --- | --- | --- |
| **Train** | `2026-01-01 00:01:00` → `2026-01-21 23:59:00` | `2026-01-01 00:00:00` → `2026-01-22 00:14:00` | `46.0 min` (vers Val) | `0` |
| **Validation** | `2026-01-22 01:10:00` → `2026-01-26 12:00:00` | `2026-01-22 01:00:00` → `2026-01-26 12:15:00` | `45.0 min` (vers Test) | `0` |
| **Test** | `2026-01-26 13:11:00` → `2026-01-30 23:44:00` | `2026-01-26 13:00:00` → `2026-01-30 23:59:00` | — (`6 526.0 min` depuis Train) | `0` |

---

## 3. Effectifs et pondérations `sample_weight` recalculés

| Fréquence | Train ($N_f$) | Poids $w_f$ (Train seul) | Somme poids ($\sum w$) | Part Train | Validation ($N_f$) | Test ($N_f$) |
| --- | --- | --- | --- | --- | --- | --- |
| **1 min** | `30 239` | `0.337478` | `10 205.0000` | **`25.0000 %`** | `6 411` | `6 394` |
| **5 min** | `6 047` | `1.687614` | `10 205.0000` | **`25.0000 %`** | `1 283` | `1 278` |
| **10 min** | `3 023` | `3.375786` | `10 205.0000` | **`25.0000 %`** | `642` | `639` |
| **20 min** | `1 511` | `6.753805` | `10 205.0000` | **`25.0000 %`** | `321` | `320` |
| **Total** | **`40 820`** | Moyenne `1.0000` | **`40 820.0000`** | **`100.0000 %`** | **`8 657`** | **`8 631`** |

---

## 4. Sélection sur Validation et métriques recalculées depuis l'artefact

- **Audit du code [DHT/ml_train_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train_c1.py) :** la boucle `for params in candidate_configs` ajuste chaque candidat sur `(X_train, y_train, sample_weight=sample_weights)` et compare uniquement `val_eval["macro_average"]["mae"]`. Le meilleur jeu (`n_estimators=100, max_depth=10, min_samples_leaf=10, random_state=42, n_jobs=-1`, `macro_mae = 0.3509`) est retenu avant tout appel à `X_test`.

### 4.1 Métriques recalculées sur Test (comparées à `RESULTATS_IA_C1.md` et à la persistance)

| Fréquence | Lignes | RF MAE recalculée | RF RMSE recalculé | RF R² recalculé | Persistance MAE | Persistance RMSE | Persistance R² | Gain MAE | Écart rapport |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **1 min** | `6 394` | `0.2762` | `0.4935` | `0.6524` | `0.7544` | `0.9242` | `-0.2192` | `63.39 %` | `0.0000` |
| **5 min** | `1 278` | `0.2903` | `0.5231` | `0.6103` | `0.7526` | `0.9238` | `-0.2152` | `61.43 %` | `0.0000` |
| **10 min** | `639` | `0.3034` | `0.5514` | `0.5736` | `0.7539` | `0.9253` | `-0.2006` | `59.76 %` | `0.0000` |
| **20 min** | `320` | `0.3615` | `0.6218` | `0.4522` | `0.7286` | `0.8998` | `-0.1471` | `50.38 %` | `0.0000` |
| **Macro** | — | **`0.3079`** | **`0.5474`** | **`0.5721`** | `0.7474` | `0.9183` | `-0.1955` | — | `0.0000` |
| **Poolé** | `8 631` | **`0.2835`** | **`0.5077`** | **`0.6328`** | `0.7532` | `0.9234` | `-0.2145` | — | `0.0000` |

### 4.2 Cohérence Validation & Train (vérifiée à `0.0000` près)
- **Train :** Macro `MAE=0.2717 / RMSE=0.4954 / R²=0.7580` (vs Persistance `0.7908`) ; Poolé `0.2822 / 0.5240 / 0.7302`.
- **Validation :** Macro `MAE=0.3509 / RMSE=0.6371 / R²=0.7172` (vs Persistance `0.7677`) ; Poolé `0.3279 / 0.6047 / 0.7484`.

---

## 5. Artefact, reproductibilité et intégrité du système

- **Métadonnées vérifiées dans [DHT/ml/rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) :** `1 867 705` octets, `frequencies_minutes = [1, 5, 10, 20]`, `default_frequency_minutes = 20`, `sklearn = 1.10.0`, `pandas = 3.1.2`, `numpy = 2.5.5`, `joblib = 1.6.0`.
- **Reproductibilité :** entre deux rechargements indépendants (`joblib.load`), l'écart maximal observé sur Train, Validation et Test est de `3.553e-15` (°C), uniquement dû à l'ordre d'agrégation multi-thread (`n_jobs=-1`), soit une égalité numérique stricte (`np.allclose` validé).
- **Intégrité des fichiers et données :**
  - Ancien artefact [rf_temp_15m.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m.joblib) intact (`1 686 798` octets, `mtime = 1798239725.0739222`).
  - CSV source `C:\Users\pc\Downloads\cold_chain (1).csv` intact (`1 887 687` octets, `mtime = 1798238284.3967106`).
  - Base [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) intacte (`DHT_measurement count = 2`), aucune migration créée, aucune modification Django.

---

## Conclusion de l'audit

**VALIDÉ** — Le protocole C1 multi-fréquences (`1`, `5`, `10`, `20 min`), le découpage temporel sans chevauchement (`> 35 min` sur observations brutes), la pondération `sample_weight` (`25 %` par fréquence sur Train), l'indépendance de Validation/Test, les métriques publiées dans [RESULTATS_IA_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/RESULTATS_IA_C1.md) et l'artefact [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) sont entièrement conformes et exacts.
