# ANALYSE_COMPATIBILITE_IA_CAHIER_CHARGES — Prédiction IA à 15 minutes

Analyse technique comparative entre le modèle IA déjà entraîné ([DHT/ml/rf_temp_15m.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m.joblib)) et les exigences réelles du cahier des charges **Cold Chain Monitoring**.

> **Portée :** document d'analyse uniquement. Aucun code, aucune API, aucun modèle, aucune migration et aucune donnée (`db.sqlite3`, `cold_chain (1).csv`) n'ont été modifiés.

---

## 1. Exigences exactes du cahier des charges

Les exigences retenues pour le volet IA et la collecte capteur sont :
- **Technologies IA :** Python, Pandas et Scikit-learn (`RandomForestRegressor`).
- **Dataset initial :** dataset synthétique de **43 200 lignes** préparé sous Google Colab (`cold_chain (1).csv`).
- **Adaptation aux données réelles :** le modèle doit être exploitable sur les données réelles des capteurs enregistrées par Django dans `Measurement`.
- **Horizon de prédiction :** prévoir la température **15 minutes à l'avance** (`t + 15 min`).
- **Fréquence d'envoi des mesures :** **configurable**, avec une **valeur par défaut de 20 minutes**.
- **Rôle de l'IA :** l'IA reste **complémentaire** au système de surveillance réel (les alertes, incidents et décisions critiques reposent exclusivement sur les mesures réelles).

---

## 2. État réel du modèle IA et du projet

### 2.1 État réel de l'artefact et du code IA
L'inspection directe de [DHT/ml_features.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features.py), [DHT/ml_train.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train.py) et [DHT/ml/rf_temp_15m.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m.joblib) montre :
- **Pas temporel figé à l'entraînement :** `STEP_SECONDS = 60` (**1 mesure par minute**).
- **Fenêtre historique figée :** `WINDOW_MINUTES = 15` (`16` points consécutifs espacés de `60 s`).
- **17 variables d'entrée exigées :**
  - `temperature_t`, `humidity_t`, `hour`, `minute` (4 variables instantanées) ;
  - `temp_lag_1`, `temp_lag_5`, `temp_lag_10`, `temp_lag_15` (4 lags de température à `-1`, `-5`, `-10`, `-15 min`) ;
  - `hum_lag_5`, `hum_lag_15` (2 lags d'humidité à `-5`, `-15 min`) ;
  - `temp_diff_5`, `temp_diff_15`, `hum_diff_5` (3 variations sur `5` et `15 min`) ;
  - `temp_mean_15`, `temp_std_15`, `temp_min_15`, `temp_max_15` (4 statistiques glissantes sur `16` points à 1 min).
- **Métriques observées sur le dataset synthétique :** `MAE test = 0.2783 °C`, `RMSE test = 0.5006 °C`, `R² test = 0.6421`.

### 2.2 État réel de Django et du dashboard
- [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py) : `Measurement` ne stocke que `refrigerator`, `sensor`, `temperature`, `humidity`, `recorded_at`.
- [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py) : aucune variable de fréquence d'envoi (ex. `20 min`) n'est encore définie dans la configuration Django (et aucun sketch ESP8266 n'est présent dans ce dépôt).
- [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py) : `DashboardAPIView` retourne `"prediction_15m": None`.
- [DHT/static/DHT/js/dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js) : affiche un état neutre si `prediction_15m === null`, et formate `Number(data.prediction_15m).toFixed(1) + " °C"` si une valeur numérique est fournie.
- [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) : contient `2` mesures historiques (`24.5 °C / 54.0 %` à `09:05:29` et `23.5 °C / 55.0 %` à `09:09:39` le `12/11/2026`, soit un écart de `4 min 10 s`).

---

## 3. Différences entre données synthétiques et données réelles

| Critère | Dataset synthétique (`cold_chain (1).csv`) | Système réel (cahier des charges) | Base actuelle (`db.sqlite3`) |
| --- | --- | --- | --- |
| **Nombre de mesures** | `43 200` lignes (30 jours) | Flux continu croissant dans le temps | `2` mesures |
| **Fréquence d'envoi** | Fixe : **1 minute** (`60 s`) | **Configurable, 20 minutes par défaut** | Irrégulière (`4 min 10 s` entre les 2 points) |
| **Variables disponibles** | 7 colonnes (`Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status` incluses) | 3 données capteur (`recorded_at`, `temperature`, `humidity`) | 3 données (`recorded_at`, `temperature`, `humidity`) |
| **Plage thermique vue** | `3.3 °C` à `11.762 °C` (aucune `< 2 °C`) | Anomalies possibles `< 2 °C` et `> 8 °C` | `23.5 °C` et `24.5 °C` |

---

## 4. Analyse de compatibilité temporelle

### 4.1 Calculabilité des 17 features actuelles avec un envoi toutes les 20 minutes
Si un capteur réel fonctionne avec la fréquence par défaut du cahier des charges (**1 mesure toutes les 20 minutes**), aux instants `..., t - 40 min, t - 20 min, t` :
- **4 features restent calculables** à l'instant `t` : `temperature_t`, `humidity_t`, `hour`, `minute`.
- **13 features deviennent mathématiquement incalculables** sans inventer ou interpoler de données :
  - **`temp_lag_1`, `temp_lag_5`, `temp_lag_10`, `temp_lag_15`, `hum_lag_5`, `hum_lag_15` :** aucune mesure réelle n'existe à `t - 1`, `t - 5`, `t - 10` ou `t - 15` minutes (la mesure précédente date de `t - 20 min`).
  - **`temp_diff_5`, `temp_diff_15`, `hum_diff_5` :** dépendent directement des lags inexistants à `-5` et `-15 min`.
  - **`temp_mean_15`, `temp_std_15`, `temp_min_15`, `temp_max_15` :** une fenêtre de `15` minutes (`[t - 15 min, t]`) ne contient qu'**une seule mesure réelle** (`t`) lorsque le capteur émet toutes les `20` minutes ; elle ne permet ni moyenne sur 16 points ni calcul d'écart-type significatif.

### 4.2 Conséquences sur la cible `+15 minutes`
- **En entraînement sur `cold_chain (1).csv` :** le CSV dispose d'une mesure chaque minute, donc la cible réelle `Temperature(t + 15 min)` existe même si l'on ne fournit en entrée que des observations espacées de `20 minutes` (ou l'instant `t` + un historique espacé de `20 minutes`).
- **En évaluation ou ré-entraînement futur sur mesures réelles à 20 min :** si le capteur n'envoie que toutes les `20 min`, la mesure réelle suivante arrivera à `t + 20 min` (et non `t + 15 min`), ce qui empêcherait un futur ré-entraînement supervisé direct à exactement `+15 min` sur données réelles sans ajustement du pas réel.

### 4.3 Règles techniques non validées à écarter
Les valeurs proposées à titre indicatif dans l'audit précédent (`AUDIT_INTEGRATION_IA.md`) :
- Seuil de fraîcheur de **5 minutes** ;
- Tolérance de **29 secondes** autour d'une grille à 1 minute ;
- Hypothèse implicite d'un envoi **chaque minute** ;

**ne font pas partie du cahier des charges** et entrent en contradiction directe avec la fréquence par défaut de **20 minutes** (un seuil de fraîcheur de 5 minutes invaliderait les mesures pendant 15 minutes sur chaque cycle de 20 minutes). Elles ne doivent donc pas être implémentées.

---

## 5. Comparaison des solutions techniques possibles

### Solution A — Conserver le modèle actuel (`rf_temp_15m.joblib` à 17 features, grille 1 minute)
- **Fonctionnement :** le modèle n'est appelé que s'il existe 16 mesures réelles couvrant les 15 dernières minutes à pas d'environ 1 minute ; sinon `prediction_15m` retourne `null`.
- **Avantages :** aucun réentraînement ; modèle déjà validé (`MAE test = 0.2783 °C`).
- **Limites :** **incompatible avec la fréquence par défaut de 20 minutes**. En conditions normales conformes au cahier des charges (envoi toutes les 20 minutes), `prediction_15m` retournerait **`null` en permanence**.

### Solution B — Adapter uniquement la préparation des données réelles sans réentraîner le modèle actuel
- **Fonctionnement envisagé :** essayer de fabriquer les 17 colonnes attendues par le modèle actuel à partir de mesures reçues toutes les 20 minutes.
- **Analyse :** pour produire `temp_lag_1`, `temp_lag_5`, `temp_lag_10`, `temp_lag_15`, `hum_lag_5`, `hum_lag_15` et `temp_std_15`, il faudrait **interpoler**, **dupliquer** (*forward-fill*) ou **extrapoler** les mesures manquantes entre `t - 20 min` et `t`.
- **Verdict :** **techniquement incompatible avec l'interdiction d'inventer, dupliquer ou interpoler artificiellement les données**, et produirait des features faussées (ex. `temp_diff_5 = 0`, `temp_std_15 = 0`). **Solution rejetée.**

### Solution C — Entraîner un modèle adapté à une fréquence configurable (20 minutes par défaut) sur `cold_chain (1).csv`
Deux variantes propres respectent le principe « zéro donnée inventée » en tirant parti du fait que `cold_chain (1).csv` connaît la vraie cible $T(t + 15\text{ min})$ à chaque minute :

1. **Variante C1 (Modèle basé sur l'état instantané + pente réelle normalisée par $\Delta t$) :**
   - Features indépendantes d'un pas fixe de 1 min :
     `temperature_t`, `humidity_t`, `hour`, `minute`, plus (si une mesure précédente réelle existe) la variation normalisée par minute `(T(t) - T_prev) / dt_minutes` et `(H(t) - H_prev) / dt_minutes` (ou l'écart brut avec `dt_minutes` en feature).
   - *Avantage :* fonctionne nativement avec la fréquence par défaut de **20 minutes**, mais aussi si l'utilisateur configure **10 min, 5 min ou 1 min**, avec seulement **2 mesures réelles récentes** et sans aucune interpolation.
   - *Limite :* nécessite un entraînement dédié avec échantillonnage cohérent des paires `(t_prev, t)` (ex. `dt = 20 min` par défaut, ou plage configurable) et une évaluation `MAE`/`RMSE`/`R²` pour vérifier que la précision reste supérieure à la persistance.

2. **Variante C2 (Modèle calibré sur le pas configuré de 20 minutes) :**
   - Extraire depuis `cold_chain (1).csv` des features basées sur des pas multiples de **20 minutes** (`temperature_t`, `humidity_t`, `hour`, `minute`, `temp_lag_20`, `hum_lag_20`, `temp_diff_20` entre `t` et `t - 20 min`, cible toujours `T(t + 15 min)`).
   - *Avantage :* très simple, utilise uniquement des mesures réelles espacées de 20 min (aucune interpolation).
   - *Limite :* si la fréquence configurée par l'utilisateur change (ex. passe de 20 min à 5 min), un modèle calé uniquement sur `lag_20` ne correspond plus sans réentraînement (ou sélection d'un modèle par fréquence).

---

## 6. Solution compatible avec le cahier des charges et justification

**Solution recommandée : Solution C (Variante C2 pour le défaut 20 min, ou Variante C1 si la fréquence varie dynamiquement sans réentraînement).**

- **Pourquoi la Solution C1/C2 est la seule conforme au cahier des charges :**
  1. Elle respecte la **fréquence par défaut de 20 minutes** sans exiger d'envoi chaque minute.
  2. Elle n'exige **aucune interpolation, duplication ni invention** de mesures intermédiaires.
  3. Elle exploite pleinement le dataset synthétique Google Colab (`43 200` lignes à 1 min) qui permet d'apprendre la cible exacte à **`t + 15 minutes`** même à partir de mesures espacées de `20 minutes`.
  4. Elle garde le modèle actuel (`1 min`) comme référence documentée de comparaison, sans bloquer le fonctionnement nominal du système de surveillance ni les alertes réelles.

### Règles techniques indispensables nécessitant une validation utilisateur
Avant toute implémentation de la Solution C, deux règles absentes du cahier des charges doivent être explicitement validées :
1. **Choix entre C1 (features normalisées par `dt_minutes`, compatible multi-fréquences) et C2 (features fixes à `20 minutes`, nécessitant de garder `20 min` ou de réentraîner si la fréquence change)** :
   - Sans validation de ce choix, on ne peut pas garantir le comportement lorsque l'utilisateur modifie la fréquence d'envoi configurée.
2. **Délai maximal d'obsolescence lié à la fréquence configurée `F` (par défaut `F = 20 min`)** :
   - Si un capteur configuré à `20 min` est débranché depuis plusieurs jours (comme les `2` mesures du `12/11/2026` dans `db.sqlite3`), retourner une prédiction à `+15 min` serait trompeur. Une règle proportionnelle à la fréquence configurée (par exemple : considérer les données obsolètes si l'âge de la dernière mesure dépasse `2 × F`, soit `40 minutes` quand `F = 20 min`, ou un seuil explicite choisi par l'utilisateur) est indispensable pour décider proprement quand retourner `prediction_15m = null`.

---

## 7. Limites et risques

1. **Précision attendue moindre à 20 minutes qu'à 1 minute :** prédire `t + 15 min` en ayant vu la température pour la dernière fois à `t - 20 min` (au lieu de `t - 15 / -10 / -5 / -1 min`) donne moins d'information sur la dynamique immédiate ; le modèle devra impérativement être réévalué face à la baseline de persistance ($\hat{T}(t+15) = T(t)$).
2. **Absence de données `< 2 °C` et de capteurs externes :** même avec la Solution C, `cold_chain (1).csv` ne descend pas sous `3.3 °C` et Django ne dispose pas de `Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status`.
3. **État actuel de `db.sqlite3` :** avec `2` mesures datées du `12/11/2026` (et un écart de `4 min 10 s`), **toutes les solutions** retournent légitimement `prediction_15m = null` tant qu'un flux réel actif n'est pas en place.
4. **Risque de sur-interprétation :** la prédiction reste purement expérimentale et indicative (jamais utilisée pour ouvrir/fermer des incidents ou déclencher des alertes).

---

## 8. Modifications nécessaires dans une future tâche (après validation)

Si la **Solution C** et les deux règles ci-dessus sont validées :
1. Ajouter le paramètre de configuration de la fréquence par défaut (`MEASUREMENT_INTERVAL_MINUTES = 20` par défaut) dans `projet/settings.py`.
2. Adapter [DHT/ml_features.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features.py) et [DHT/ml_train.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train.py) pour entraîner le modèle `RandomForestRegressor` sur des features compatibles avec la fréquence configurable de `20 minutes` (sans interpolation) et comparer les métriques (`MAE`, `RMSE`, `R²`) à la persistance.
3. Mettre à jour `RESULTATS_IA.md` et régénérer `DHT/ml/rf_temp_15m.joblib`.
4. Créer `DHT/ml_service.py` (cache modèle, vérification de fraîcheur basée sur la fréquence configurée, calcul des features sans inventer de mesures, retour `None` si insuffisant/obsolète/erreur).
5. Brancher `DHT/ml_service.py` sur `prediction_15m` dans `DashboardAPIView` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py)) et ajouter les tests unitaires dédiés dans [DHT/tests.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py).
