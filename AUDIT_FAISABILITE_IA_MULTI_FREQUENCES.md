# AUDIT_FAISABILITE_IA_MULTI_FREQUENCES — Audit de la variante C1

Audit technique de faisabilité en lecture seule (simulations exécutées en mémoire uniquement, sans modifier aucun fichier, ni réentraîner/sauvegarder de modèle, ni toucher à [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) ou `cold_chain (1).csv`).

---

## 1. Méthodologie

1. **Source utilisée :** `C:\Users\pc\Downloads\cold_chain (1).csv` (`43 200` lignes réelles du `2026-01-01 00:00:00` au `2026-01-30 23:59:00`, pas d'origine `60 s`, colonnes utilisées : `Timestamp`, `Temperature`, `Humidity` uniquement).
2. **Sélection par fréquence sans interpolation :** pour chaque fréquence `F ∈ {1, 5, 10, 20}` minutes, sélection stricte des lignes réelles `raw.iloc[::F]`. Aucune mesure intermédiaire n'a été inventée, dupliquée ni interpolée.
3. **Variables C1 évaluées (9 features strictement causales `≤ t`) :**
   - `temperature_t` : température de la dernière mesure réelle ;
   - `humidity_t` : humidité de la dernière mesure réelle ;
   - `hour`, `minute` : heure et minute de la mesure ;
   - `dt_minutes` : durée réelle en minutes entre les deux dernières mesures sélectionnées ;
   - `temp_delta`, `hum_delta` : variations réelles de température et d'humidité depuis la mesure précédente ;
   - `temp_rate_per_min`, `hum_rate_per_min` : variations normalisées par `dt_minutes`.
4. **Cible :** `target = Temperature(t + 15 min)` recherchée exactement par correspondance de `Timestamp + 15 min` dans le CSV original (`43 200` points).
5. **Découpage anti-fuite :** séparation chronologique `70 % / 15 % / 15 %` avec zone tampon temporelle stricte `≥ F + 15 min` (et `35 min` pour le modèle global multi-fréquences).

---

## 2. Résultats pour chaque fréquence (sélection de lignes réelles)

| Fréquence `F` | Lignes sélectionnées | Sans mesure précédente (`t=0`) | Sans cible `t+15` en fin de CSV | Total exclu | **Échantillons utilisables** | Période utilisable | Points `> 8 °C` (entrée / cible) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **1 min** | `43 200` | `1` | `15` | `16` | **`43 184`** | `01/01 00:01` → `30/01 23:44` | `672` / `672` |
| **5 min** | `8 640` | `1` | `3` | `4` | **`8 636`** | `01/01 00:05` → `30/01 23:40` | `136` / `136` |
| **10 min** | `4 320` | `1` | `1` | `2` | **`4 318`** | `01/01 00:10` → `30/01 23:40` | `66` / `70` |
| **20 min** | `2 160` | `1` | `0` | `1` | **`2 159`** | `01/01 00:20` → `30/01 23:40` | `32` / `34` |

### Détail des échantillons impossibles à exploiter
- **Premier point (`2026-01-01 00:00:00`) :** exclu pour toutes les fréquences car il ne possède pas de mesure antérieure pour calculer `dt_minutes`, `temp_delta` et `hum_delta`.
- **Points en fin de mois sans cible `t + 15 min` dans le CSV :**
  - `1 min` : `15` lignes (`23:45` → `23:59` le `30/01`) ;
  - `5 min` : `3` lignes (`23:45`, `23:50`, `23:55` le `30/01`) ;
  - `10 min` : `1` ligne (`23:50` le `30/01`, dont `t + 15 min = 00:05` le `31/01` est hors fichier) ;
  - `20 min` : `0` ligne (le dernier point sélectionné est `23:40`, dont `t + 15 min = 23:55` existe dans le CSV).

---

## 3. Nombre d'échantillons utilisables et répartition chronologique

| Fréquence | Train (`~70 %`) | Validation (`~15 %`) | Test (`~15 %`) | Zone tampon appliquée |
| --- | --- | --- | --- | --- |
| **1 min** | `30 229` | `6 478` | `6 445` | `16 min` |
| **5 min** | `6 046` | `1 296` | `1 286` | `20 min` |
| **10 min** | `3 023` | `648` | `643` | `25 min` |
| **20 min** | `1 512` | `324` | `321` | `35 min` |
| **Poolé C1 (1+5+10+20 min)** | `40 824` (`≤ 22/01 00:00`) | `8 702` (`22/01 00:36` → `26/01 12:00`) | `8 679` (`> 26/01 12:35`) | `35 min` |

---

## 4. Faisabilité de la prédiction à +15 minutes

- **À 1, 5, 10 et 20 minutes :** la prédiction à `+15 min` est **techniquement faisable** sur le dataset synthétique uniquement à partir des 9 variables C1 (sans `Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status` et sans interpolation).
- **Point fort de C1 pour Django :** seules **2 mesures réelles consécutives** suffisent pour calculer les 9 variables d'entrée (au lieu de 16 mesures espacées d'exactement 1 minute dans le modèle actuel).

---

## 5. Risques de fuite de données (*data leakage*)

1. **Concaténation multi-fréquences mal découpée :** si l'on découpe chaque fréquence séparément ou par indice après concaténation, un instant `t` présent à `1 min` dans Train pourrait se retrouver à `20 min` dans Validation/Test. **Parade obligatoire :** découpage global par **borne temporelle (`Timestamp`)** avec une zone tampon `≥ max(F) + 15 min = 35 min`.
2. **Division par `dt_minutes <= 0` en production :** deux requêtes Django arrivant dans la même milliseconde/seconde pourraient produire `dt_minutes = 0`. **Parade :** vérifier `dt_minutes > 0`.
3. **Dérive hors distribution sur `dt_minutes` :** si un capteur s'arrête plusieurs heures puis redémarre (`dt_minutes = 180` ou plusieurs jours comme les `2` mesures du `12/11/2026`), `dt_minutes` sort de la plage `[1, 20]` apprise et `temp_rate_per_min` perd son sens physique.

---

## 6. Comparaison avec la baseline de persistance (Test indépendant)

Simulations en mémoire (`RandomForestRegressor`, `n_estimators=100`, `max_depth=10`, `random_state=42`) sur le jeu de **Test** :

### 6.1 Modèles entraînés par fréquence individuelle vs Persistance ($\hat{T}(t+15)=T(t)$)

| Fréquence | Persistance MAE / RMSE / R² | RF C1 dédié MAE / RMSE / R² | Gain MAE |
| --- | --- | --- | --- |
| **1 min** (`6 445` test) | `0.7568` / `0.9269` / `-0.2192` | **`0.2707`** / **`0.4952`** / **`0.6520`** | `-64.2 %` |
| **5 min** (`1 286` test) | `0.7545` / `0.9262` / `-0.2199` | **`0.2967`** / **`0.5331`** / **`0.5959`** | `-60.7 %` |
| **10 min** (`643` test) | `0.7546` / `0.9271` / `-0.2055` | **`0.3137`** / **`0.5505`** / **`0.5750`** | `-58.4 %` |
| **20 min** (`321` test) | `0.7309` / `0.9022` / `-0.1512` | **`0.3537`** / **`0.6051`** / **`0.4822`** | `-51.6 %` |

### 6.2 Modèle unique poolé multi-fréquences C1 (`40 824` train) évalué sur le Test

| Fréquence testée | Persistance MAE / RMSE / R² | RF Multi-fréquences C1 MAE / RMSE / R² |
| --- | --- | --- |
| **1 min** (`6 429` test) | `0.7565` / `0.9268` / `-0.2258` | **`0.2698`** / **`0.4924`** / **`0.6541`** |
| **5 min** (`1 285` test) | `0.7543` / `0.9262` / `-0.2227` | **`0.2862`** / **`0.5252`** / **`0.6068`** |
| **10 min** (`643` test) | `0.7546` / `0.9271` / `-0.2055` | **`0.2978`** / **`0.5462`** / **`0.5816`** |
| **20 min** (`322` test) | `0.7288` / `0.9008` / `-0.1453` | **`0.3880`** / **`0.6605`** / **`0.3842`** |

**Observation importante :** le modèle unique multi-fréquences C1 bat nettement la persistance à toutes les fréquences (`1`, `5`, `10` et `20 min`). Toutefois, sans pondération (`sample_weight`), `1 min` représente `74 %` des lignes d'entraînement (`30 229 / 40 824`) contre seulement `3.7 %` pour `20 min` (`1 512 / 40 824`), ce qui explique que la `MAE` à `20 min` soit meilleure sur le modèle dédié (`0.3537 °C`) que sur le pooling brut (`0.3880 °C`).

---

## 7. Limites du dataset et analyse de l'obsolescence

1. **Effectif réduit à 20 min :** `2 159` échantillons utilisables au total dont seulement `32` entrées et `34` cibles `> 8 °C` (`~5` excursions chaudes en Test), et **`0` mesure `< 2 °C`** sur tout le fichier.
2. **Déséquilibre entre fréquences dans un pooling brut :** à `1 min` il y a `20 ×` plus de lignes qu'à `20 min`.
3. **Origine synthétique et absence de 4 variables physiques :** `Ambient_Temp`, `Door_Status`, `Compressor` et `Power_Status` ne sont pas dans Django.
4. **Nécessité d'une règle d'obsolescence (non définie dans le cahier des charges) :**
   - Le cahier des charges ne définit **aucun** seuil chiffré d'ancienneté maximale de la dernière mesure ni d'écart `dt_minutes` maximal entre deux mesures.
   - *Conséquence technique :* sans garde-fou d'obsolescence, un capteur arrêté depuis des jours (ou les `2` mesures historiques du `12/11/2026` dans `db.sqlite3`) continuerait soit à produire une prédiction périmée, soit à calculer une pente erronée sur un `dt_minutes` gigantesque. Une règle explicite liée à la fréquence configurée devra donc être validée avant l'implémentation en production.

---

## 8. Recommandation technique

- **Adopter la variante C1** (9 features causales avec `dt_minutes` et variations normalisées), car elle est **directement compatible** avec la fréquence par défaut de **20 minutes** tout en restant valide si l'utilisateur configure `1`, `5` ou `10` minutes, sans aucune interpolation.
- Lors de l'entraînement du modèle unique multi-fréquences C1, appliquer une **pondération équilibrée par fréquence** (`sample_weight` inversement proportionnel au nombre de lignes de chaque fréquence) afin d'éviter que le sous-ensemble `1 min` n'écrase la précision à `20 min` (la fréquence par défaut).
- Conserver `prediction_15m = null` tant que moins de `2` mesures réelles valides sont disponibles ou que les seuils de fraîcheur/écart validés ne sont pas respectés.

---

## 9. Points nécessitant une validation de l'utilisateur

Avant toute modification du code ou réentraînement :
1. **Validation de la variante C1** (modèle unique multi-fréquences avec pondération équilibrée pour `1`, `5`, `10`, `20` min) vs modèle dédié à `20` minutes uniquement.
2. **Validation de la règle d'obsolescence et de `dt_minutes` maximal** par rapport à la fréquence configurée `F` (`20 minutes` par défaut dans `settings`) :
   - Âge maximal autorisé de la dernière mesure (`now - latest.recorded_at`) au-delà duquel `prediction_15m` retourne `null` (ex. à définir en fonction de `F`, comme `2 × F` ou `F + marge`) ;
   - Écart maximal autorisé entre les deux dernières mesures (`dt_minutes`) pour que la pente `temp_rate_per_min` reste physiquement valide.
3. **Validation de la fréquence configurable par défaut (`20 minutes`)** dans la configuration Django (`projet/settings.py`).
