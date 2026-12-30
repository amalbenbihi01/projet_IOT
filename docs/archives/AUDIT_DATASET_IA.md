# AUDIT_DATASET_IA — Audit technique de `cold_chain (1).csv`

Audit technique en lecture seule du fichier `C:\Users\pc\Downloads\cold_chain (1).csv` pour évaluer son utilisation dans la prédiction de température à 15 minutes (`RandomForestRegressor`), conformément au cahier des charges **Cold Chain Monitoring**.

> **Contraintes respectées :** aucun fichier existant modifié, aucune modification du CSV ou de `db.sqlite3`, aucune dépendance installée, aucun modèle entraîné.

---

## 1. Structure du CSV

- **Fichier analysé :** `C:\Users\pc\Downloads\cold_chain (1).csv` (`1 887 687` octets)
- **Nombre de lignes de données :** `43 200` (+ `1` ligne d'en-tête)
- **Nombre de colonnes :** `7` (aucune ligne avec un nombre de colonnes incorrect)

| Colonne | Type observé | Valeurs manquantes | Valeurs distinctes / détails |
| --- | --- | --- | --- |
| `Timestamp` | Chaîne `YYYY-MM-DD HH:MM:SS` | `0` | `43 200` timestamps uniques |
| `Temperature` | Numérique (`float`) | `0` | Continue (°C) |
| `Humidity` | Numérique (`float`) | `0` | Continue (%) |
| `Ambient_Temp` | Numérique (`float`) | `0` | Continue (`min=19.08`, `max=29.1`, `moy=24.0006`, `σ=2.8429`) |
| `Door_Status` | Binaire (`0` / `1`) | `0` | `0`: `41 326` \| `1`: `1 874` |
| `Compressor` | Binaire (`0` / `1`) | `0` | `0`: `30 359` \| `1`: `12 841` |
| `Power_Status` | Binaire (`0` / `1`) | `0` | `1`: `40 119` \| `0`: `3 081` |

- **Doublons :** `0` ligne dupliquée exacte, `0` timestamp dupliqué.
- **Période couverte :** du `2026-01-01 00:00:00` au `2026-01-30 23:59:00` (`29 jours, 23 h 59 min`, soit 30 jours complets).
- **Fréquence des mesures :** strictement régulière à **`60.0` secondes** (`1` mesure/minute sur l'ensemble des `43 199` intervalles consécutifs).

---

## 2. Qualité des données

### 2.1 Statistiques descriptives

| Variable | Minimum | Maximum | Moyenne | Écart-type (échantillon) |
| --- | --- | --- | --- | --- |
| **Temperature (°C)** | `3.3` | `11.762` | `4.7239` | `1.0182` |
| **Humidity (%)** | `56.42` | `84.74` | `66.4343` | `2.8565` |

### 2.2 Répartition par rapport à la plage Cold Chain (`2–8 °C`)

| Plage de température | Nombre de mesures | Part du dataset |
| --- | --- | --- |
| `< 2 °C` | `0` | `0.00 %` |
| `2 °C ≤ T ≤ 8 °C` | `42 528` | `98.44 %` |
| `> 8 °C` | `672` | `1.56 %` |
| **Total** | **`43 200`** | **`100.00 %`** |

*(Observation sur les `672` mesures `> 8 °C` : `268` coïncident avec `Power_Status = 0` et `148` avec `Door_Status = 1`.)*

### 2.3 Cohérence chronologique
- **Ordre temporel strict :** `0` inversion chronologique et `0` écart différent de `60.0` secondes (`43 199 / 43 199` pas de 1 minute).

---

## 3. Préparation de la prédiction (`t + 15 min`)

### 3.1 Construction de la cible
- Grâce au pas strictement constant de `60` secondes et à l'absence totale de trous :
  - Pour tout index $i$, l'enregistrement $i + 15$ correspond exactement à `Timestamp(i) + 15 minutes`.
  - Vérification directe sur les timestamps : **`43 185`** correspondances exactes `t + 15 min` sur `43 200` lignes (seules les **`15`** dernières lignes de la fin de série n'ont pas de cible disponible et doivent être écartées avant l'entraînement).
  - La cible s'obtient directement par décalage temporel : `target = Temperature.shift(-15)`.

### 3.2 Variables disponibles à l'instant `t`
- **Dans le CSV uniquement (hors capteur réel) :** `Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status`.
- **Réellement disponibles en temps réel dans Django (`Measurement`) à l'instant `t` :**
  - `temperature(t)` et `humidity(t)` ;
  - Variables temporelles dérivées uniquement du passé `≤ t` :
    - Lags passés : `T(t-1)`, `T(t-5)`, `T(t-10)`, `T(t-15)`, `H(t-5)`, `H(t-15)` ;
    - Tendances et variations passées : `T(t) - T(t-5)`, `T(t) - T(t-15)` ;
    - Statistiques glissantes causales (fenêtre `≤ t`) : moyenne, écart-type, min, max sur 15 minutes ;
    - Composantes horaires extraites de `Timestamp` / `recorded_at` (`hour`, `minute`).

### 3.3 Prévention de la fuite de données (*data leakage*)
1. **Découpage chronologique strict :** séparer entraînement et validation par ordre temporel (ex. `80 %` début de série pour l'entraînement, `20 %` fin de série pour le test) — **ne jamais mélanger aléatoirement** (`shuffle=False`), car deux minutes consécutives sont fortement corrélées.
2. **Features strictement causales :** aucune statistique (moyenne, min, max, écart-type) ne doit inclure d'instant $> t$.
3. **Exclusion de la cible et des états futurs :** retirer les 15 dernières lignes dépourvues de cible sans imputation artificielle.

---

## 4. Compatibilité avec Django (`DHT.models.Measurement`)

| Colonne du CSV | Champ équivalent dans `Measurement` | Compatibilité |
| --- | --- | --- |
| `Timestamp` | `recorded_at` (`DateTimeField`, UTC) | **Compatible** *(normaliser le fuseau si `hour`/`minute` sont utilisés ; le CSV n'indique pas de fuseau)* |
| `Temperature` | `temperature` (`FloatField`) | **Compatible** |
| `Humidity` | `humidity` (`FloatField`) | **Compatible** |
| `Ambient_Temp` | *Aucun* | **Absente de Django** (non mesurée par DHT11) |
| `Door_Status` | *Aucun* | **Absente de Django** (aucun capteur de porte) |
| `Compressor` | *Aucun* | **Absente de Django** (aucun capteur compresseur) |
| `Power_Status` | *Aucun* | **Absente de Django** (aucun capteur d'alimentation) |

**Impact majeur :** un modèle entraîné avec `Ambient_Temp`, `Door_Status`, `Compressor` ou `Power_Status` **ne pourrait pas prédire** dans `GET /api/dashboard/` car `Measurement` ne dispose pas de ces 4 colonnes. Pour être compatible avec le projet Django existant, le futur modèle devra être entraîné **uniquement sur `Temperature`, `Humidity`, `Timestamp`** et leurs features temporelles passées.

---

## 5. Conclusion

### Points positifs
- Dataset complet (`43 200` lignes), sans valeurs manquantes ni doublons.
- Pas temporel parfait de `60 s` permettant d'obtenir `43 185` cibles exactes à `t + 15 min`.
- Contient `672` mesures en dépassement `> 8 °C` utiles pour observer les dérives chaudes.
- Colonnes `Timestamp`, `Temperature` et `Humidity` directement alignées avec `Measurement`.

### Limites
1. **4 colonnes explicatives absentes de Django (`Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status`) :** ces causes physiques de dérive thermique ne sont pas disponibles lors de l'inférence en production, ce qui peut réduire la précision du modèle lorsqu'on se limite à `Temperature` et `Humidity`.
2. **Absence d'anomalies froides (`< 2 °C`) :** le minimum est de `3.3 °C`, le modèle ne verra donc aucun épisode de gel lors de l'entraînement.
3. **Origine synthétique et fréquence fixe (60 s) :** si l'ESP8266 réel envoie à une autre fréquence (ex. toutes les `5 s` ou `2 min`) ou si le réfrigérateur physique a une inertie différente, un rééchantillonnage sur grille de 1 minute et un futur ré-entraînement sur mesures réelles seront nécessaires.
4. **Localisation actuelle du fichier :** le CSV se trouve dans `C:\Users\pc\Downloads\cold_chain (1).csv` et non dans le dépôt du projet.

### Faisabilité d'une prédiction à 15 minutes
- **Oui, techniquement faisable** avec `RandomForestRegressor` sur les features dérivées uniquement de `Temperature`, `Humidity` et `Timestamp` (lags et tendances sur fenêtre glissante passée), tout en mesurant lors de la future phase d'entraînement les performances (`MAE`, `RMSE`, `R²`) sans les 4 colonnes absentes de Django.

### Informations à préciser par rapport au cahier des charges
1. **Fréquence réelle d'envoi de l'ESP8266** (pour calibrer le rééchantillonnage lors de l'inférence Django).
2. **Erreur maximale acceptable (`MAE`)** pour valider le modèle avant activation sur le dashboard.
3. **Seuil de fraîcheur et fenêtre minimale** (ex. nombre minimal de mesures récentes sur les 15–20 dernières minutes pour calculer une prédiction plutôt que retourner `null`).
4. **Confirmation du périmètre des features** : entraîner exclusivement sur `Temperature`, `Humidity` et `Timestamp` (recommandé pour compatibilité stricte avec `Measurement` sans ajouter de capteurs matériels).
