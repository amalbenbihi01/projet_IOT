# PLAN_TECHNIQUE_IA — Prédiction de température à 15 minutes (Random Forest)

Plan technique d'étude et de préparation pour l'intégration d'un modèle `RandomForestRegressor` dans le projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`), basé sur [AUDIT_IA.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_IA.md) et [AUDIT_DATASET_IA.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_DATASET_IA.md).

> **Portée de cette tâche :** document d'étude et de planification uniquement. Aucun fichier de code, aucune dépendance, aucune migration, ni aucune donnée (`db.sqlite3` ou `cold_chain (1).csv`) n'ont été modifiés.

---

## 1. Architecture proposée

```text
[Phase hors-ligne — Entraînement]
  cold_chain (1).csv (43 200 lignes, 1 min)
        │  (uniquement Timestamp, Temperature, Humidity)
        ▼
  Préparation causale des features (fenêtre 15 min) + cible T(t+15)
        │
        ▼
  Split chronologique Train (70%) / Val (15%) / Test (15%)
        │
        ▼
  RandomForestRegressor (Scikit-learn) ──▶ Artefact .joblib + métadonnées

[Phase temps réel — Django GET /api/dashboard/]
  Measurement (SQLite, dernières 15–20 min d'un réfrigérateur)
        │
        ▼
  DHT/ml_service.py (garde-fous fraîcheur & couverture + calcul features)
        │
        ├─ si modèle absent ou historique insuffisant ──▶ prediction_15m = null
        └─ si valide ──▶ prediction_15m = float (ex. 5.4 °C)
```

---

## 2. Variables d'entrée et cible

### 2.1 Colonnes autorisées et colonnes exclues
Conformément à la compatibilité vérifiée avec le modèle Django `Measurement` :
- **Colonnes utilisées depuis `cold_chain (1).csv` :** `Timestamp`, `Temperature`, `Humidity`.
- **Colonnes strictement exclues :** `Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status` *(inexistantes dans `Measurement` et non mesurées par le montage ESP8266 + DHT11)*.

### 2.2 Justification du pas et de la fenêtre historique
- **Pas temporel de référence :** `1 minute` (`60 s`), identique à la fréquence vérifiée dans `cold_chain (1).csv`.
- **Fenêtre historique causale retenue : `15 minutes` (`[t - 15 min, t]`)**.
  - *Justification :* une fenêtre égale à l'horizon de prédiction ($H = 15\text{ min}$) suffit à capter à la fois les fluctuations rapides du DHT11 (`1–5 min`) et la tendance thermique sur un quart d'heure (`10–15 min`), tout en limitant à 15 minutes la durée de collecte continue requise après démarrage d'un capteur réel.

### 2.3 Liste des variables d'entrée (17 features causales `≤ t`)

| Variable | Définition | Calcul exact (à pas de 1 min) | Données nécessaires | Disponible dans Django (`Measurement`) |
| --- | --- | --- | --- | --- |
| `temperature_t` | Température courante | $T(t)$ | `Temperature` à $t$ | Oui (`temperature`) |
| `humidity_t` | Humidité courante | $H(t)$ | `Humidity` à $t$ | Oui (`humidity`) |
| `hour` | Heure du jour (`0..23`) | `ts.hour` | `Timestamp` | Oui (`recorded_at`, normalisé en fuseau cohérent) |
| `minute` | Minute de l'heure (`0..59`) | `ts.minute` | `Timestamp` | Oui (`recorded_at`, normalisé en fuseau cohérent) |
| `temp_lag_1` | Température 1 min avant | $T(t - 1)$ | Mesure à $t - 1\text{ min}$ | Oui (historique `Measurement`) |
| `temp_lag_5` | Température 5 min avant | $T(t - 5)$ | Mesure à $t - 5\text{ min}$ | Oui |
| `temp_lag_10` | Température 10 min avant | $T(t - 10)$ | Mesure à $t - 10\text{ min}$ | Oui |
| `temp_lag_15` | Température 15 min avant | $T(t - 15)$ | Mesure à $t - 15\text{ min}$ | Oui |
| `hum_lag_5` | Humidité 5 min avant | $H(t - 5)$ | Mesure à $t - 5\text{ min}$ | Oui |
| `hum_lag_15` | Humidité 15 min avant | $H(t - 15)$ | Mesure à $t - 15\text{ min}$ | Oui |
| `temp_diff_5` | Variation thermique sur 5 min | $T(t) - T(t - 5)$ | $T(t), T(t - 5)$ | Oui |
| `temp_diff_15` | Variation thermique sur 15 min | $T(t) - T(t - 15)$ | $T(t), T(t - 15)$ | Oui |
| `hum_diff_5` | Variation d'humidité sur 5 min | $H(t) - H(t - 5)$ | $H(t), H(t - 5)$ | Oui (signal indirect d'ouverture de porte) |
| `temp_mean_15` | Moyenne glissante sur 15 min | $\text{mean}(T[t-15..t])$ | Fenêtre 16 points `≤ t` | Oui |
| `temp_std_15` | Écart-type glissant sur 15 min | $\text{std}(T[t-15..t])$ | Fenêtre 16 points `≤ t` | Oui |
| `temp_min_15` | Minimum glissant sur 15 min | $\min(T[t-15..t])$ | Fenêtre 16 points `≤ t` | Oui |
| `temp_max_15` | Maximum glissant sur 15 min | $\max(T[t-15..t])$ | Fenêtre 16 points `≤ t` | Oui |

*(Choix des lags `1, 5, 10, 15` justifié : couvre la dynamique immédiate à 1 min et des paliers espacés de 5 min sur la fenêtre de 15 min, en évitant la colinéarité de 15 lags consécutifs quasi redondants.)*

### 2.4 Variable cible (target)
- **`target_temp_15m` :** température réelle observée à $t + 15\text{ min}$ (`Temperature.shift(-15)`).
- Sur les `43 200` lignes du CSV (`43 185` cibles exactes à `t + 15 min`), en retirant les `15` premières lignes sans historique complet `[t-15..t]` et les `15` dernières lignes sans cible `t+15`, **`43 170` échantillons complets** sont exploitables sans aucune imputation.

---

## 3. Préparation des données

### 3.1 Sur le dataset d'entraînement (`cold_chain (1).csv`)
1. Charger uniquement `Timestamp`, `Temperature`, `Humidity` avec `pandas`.
2. Convertir `Timestamp` en `datetime` et trier par ordre chronologique croissant.
3. Vérifier l'unicité des timestamps et le pas constant de `60 s`.
4. Construire les 17 features strictement causales (uniquement à partir de valeurs `≤ t`) et la cible `target_temp_15m = Temperature.shift(-15)`.
5. Supprimer les lignes ayant des `NaN` aux extrémités (`15` au début, `15` à la fin).

### 3.2 Sur les données temps réel Django (`Measurement`)
Les capteurs physiques ou simulateurs n'émettant pas forcément à la seconde exacte toutes les 60 s :
1. Extraire les mesures du réfrigérateur sur une fenêtre de `20 minutes` (`recorded_at >= now - timedelta(minutes=20)`), triées par `recorded_at`.
2. Vérifier la fraîcheur de la dernière mesure et la continuité de la fenêtre (voir section 7).
3. Rééchantillonner par moyenne/interpolation linéaire bornée sur une grille régulière de `1 minute` terminée à la dernière mesure (uniquement entre points existants dans les `15–20` dernières minutes, jamais par extrapolation future), puis appliquer la **même fonction de calcul de features** qu'à l'entraînement.

---

## 4. Stratégie d'entraînement

### 4.1 Séparation chronologique stricte (aucun mélange aléatoire)
Découpage en 3 blocs temporels contigus sur les `43 170` échantillons (avec **zone tampon de 30 minutes** — `15 min` de fenêtre + `15 min` d'horizon cible — entre chaque bloc pour garantir l'absence totale de chevauchement entre les features d'un jeu et les cibles d'un autre) :
- **Train (~70 %, jours 1 à 21) :** apprentissage des arbres de décision.
- **Validation (~15 %, jours 22 à 25) :** comparaison d'hyperparamètres (`n_estimators`, `max_depth`, `min_samples_leaf`, `random_state=42`).
- **Test (~15 %, jours 26 à 30) :** évaluation finale sur la fin de série, touchée **une seule fois** après choix des hyperparamètres.

### 4.2 Prévention stricte du *Data Leakage*
- Aucune séparation aléatoire (`train_test_split(..., shuffle=True)` interdit).
- Aucune normalisation ou statistique globale calculée sur l'ensemble des 30 jours.
- Aucune fenêtre centrée (`center=False` obligatoire sur `rolling`).
- Exclusion des 4 colonnes absentes de Django.

### 4.3 Export du modèle entraîné
Sauvegarde via `joblib` dans un répertoire dédié (ex. `DHT/ml/rf_temp_15m.joblib`) contenant un dictionnaire structuré :
- `model` : instance entraînée de `RandomForestRegressor` ;
- `feature_names` : liste ordonnée des 17 features ;
- `step_seconds` (`60`), `window_minutes` (`15`), `horizon_minutes` (`15`) ;
- `metrics` : `MAE`, `RMSE`, `R²` obtenus sur Validation et Test ;
- `is_synthetic_trained` (`True`) et `sklearn_version`.

---

## 5. Évaluation du modèle

### 5.1 Métriques retenues
- **MAE (Mean Absolute Error, en °C) :** métrique principale, directement interprétable par rapport à la plage `2–8 °C`.
- **RMSE (Root Mean Squared Error, en °C) :** pénalise davantage les grosses erreurs lors des pics de dérive `> 8 °C`.
- **R² (Coefficient de détermination) :** part de variance expliquée sur le jeu de test.

### 5.2 Comparaison avec une baseline naïve
Comparer systématiquement le `RandomForestRegressor` au modèle de **persistance** ($\hat{T}(t+15) = T(t)$) sur les mêmes jeux Validation et Test : le modèle Random Forest n'est jugé utile que s'il bat nettement la persistance en `MAE` et `RMSE`.

### 5.3 Écart entre performance synthétique et capacité réelle dans Django
- Un bon score sur `cold_chain (1).csv` mesure uniquement la capacité du modèle à prédire le **générateur synthétique** sur un mois donné (`janvier 2026`).
- En production dans Django :
  - Sans `Door_Status`, `Power_Status`, `Compressor` et `Ambient_Temp`, les événements brusques (coupure de courant ou ouverture soudaine de porte venant juste de débuter) ne peuvent pas être anticipés avant que la température/humidité ne commence à bouger.
  - Les caractéristiques physiques réelles d'un réfrigérateur de laboratoire (isolation, charge thermique, cycle de dégivrage, bruit du DHT11) diffèrent du simulateur Colab.

---

## 6. Intégration Django (sans modifier l'API à ce stade)

1. **Module dédié (`DHT/ml_service.py`) :**
   - Fonction `predict_temperature_15m(refrigerator)` appelée à terme depuis `DashboardAPIView.get()` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L308)) pour renseigner `prediction_15m`.
   - Chargement du fichier `.joblib` en mémoire (cache léger au niveau du module) pour éviter une lecture disque à chaque rafraîchissement toutes les 15 s.
   - Fonction partagée de construction du vecteur des 17 features afin que l'entraînement et l'inférence utilisent **exactement le même code** de feature engineering.
2. **Endpoint existant (`GET /api/dashboard/`) :**
   - Le champ `prediction_15m` est déjà présent dans la réponse JSON (actuellement `null`).
   - Le frontend ([DHT/static/DHT/js/dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js#L180-L192)) gère déjà automatiquement `null` (affichage neutre « Non disponible ») et un nombre flottant (affichage en `°C`).
   - Aucune modification de schéma BDD ni de migration n'est nécessaire.

---

## 7. Gestion des cas où la prédiction est indisponible (`prediction_15m = null`)

`predict_temperature_15m(refrigerator)` devra retourner **`None` (`null` JSON)** dans tous les cas suivants :
1. **Modèle absent ou invalide :** fichier `.joblib` non présent, corrompu ou incompatible avec l'environnement.
2. **Aucune mesure ou historique insuffisant :** comme dans l'état actuel de `db.sqlite3` (`2` mesures seulement : `24.5 °C` et `23.5 °C` espacées de `4 min 10 s`), il est impossible de construire les lags à `5`, `10` et `15` minutes ou d'estimer une tendance fiable.
3. **Données obsolètes :** la dernière mesure enregistrée date de plus d'un seuil de fraîcheur défini (ex. `> 5 minutes` par rapport à `timezone.now()` ; les 2 mesures actuelles du `12/11/2026` datent de plusieurs semaines).
4. **Trous temporels trop importants :** un intervalle vide supérieur à un seuil (ex. `> 5 minutes` sans donnée dans la fenêtre `[t - 15 min, t]`) ou moins d'un minimum de mesures réelles dans la fenêtre (ex. `< 4` points répartis sur au moins `15 minutes` d'amplitude).
5. **Exception imprévue :** toute erreur d'inférence est interceptée, journalisée (`logger.warning`), et retourne `None` sans jamais bloquer `GET /api/dashboard/`.

---

## 8. Limites, risques et précautions

- **Insuffisance des `2` mesures actuelles :** `2` mesures ne constituent ni un jeu d'entraînement, ni une série temporelle continue sur 15 min ; la carte KPI du dashboard doit continuer à afficher `Non disponible` tant que des mesures continues n'ont pas été collectées.
- **Prédiction expérimentale uniquement :** le modèle initial étant entraîné sur un jeu **synthétique**, toute prédiction affichée ultérieurement doit être présentée explicitement comme une **estimation expérimentale indicative** issue d'un modèle statistique, et **en aucun cas comme un dispositif ou système médical certifié**.
- **Absence d'excursions `< 2 °C` dans le dataset :** le minimum observé dans `cold_chain (1).csv` est `3.3 °C` ; le modèle ne sait donc pas prédire une dérive vers le gel (`< 2 °C`), et les arbres Random Forest ne savent pas extrapoler au-delà de la plage vue à l'entraînement (`[3.3, 11.762] °C`).
- **Distinction claire données réelles / prédiction :** ne jamais stocker les prédictions dans la table `Measurement`, ne jamais déclencher d'incident ou d'alerte Email/Telegram à partir d'une prédiction (uniquement à partir des mesures réelles `Measurement`), et garder la séparation visuelle sur le dashboard.
- **Compatibilité PythonAnywhere :** vérifier la taille mémoire du `.joblib` (contrôler `max_depth` et `n_estimators` pour garder un modèle léger, ex. `< 10–20 Mo`) et les versions exactes de `scikit-learn`/`pandas`/`numpy` dans `requirements.txt`.

---

## 9. Ordre précis des futures étapes d'implémentation

1. **Étape 1 — Dépendances et emplacement dataset :** ajouter `pandas`, `scikit-learn`, `joblib` dans `.venv` et `requirements.txt` (en vérifiant la compatibilité Python 3.14 / PythonAnywhere) et placer le dataset de référence dans un emplacement défini (ou chemin configurable).
2. **Étape 2 — Module commun de features (`DHT/ml_features.py`) :** implémenter le calcul pur et testé des 17 variables causales utilisable à la fois par le script d'entraînement et par Django.
3. **Étape 3 — Script d'entraînement et évaluation (`DHT/ml_train.py` ou commande dédiée) :** entraîner `RandomForestRegressor` avec split chronologique `70 / 15 / 15` (+ zone tampon), comparer à la persistance (`MAE`, `RMSE`, `R²`), et exporter l'artefact `.joblib`.
4. **Étape 4 — Service d'inférence (`DHT/ml_service.py`) :** chargement caché du `.joblib`, rééchantillonnage des mesures récentes, garde-fous retournant `None` si insuffisant/obsolète.
5. **Étape 5 — Branchement dans `GET /api/dashboard/` et mention UI :** remplacer `"prediction_15m": None` par l'appel sécurisé à `predict_temperature_15m(refrigerator)` et ajouter la mention « Estimation expérimentale (modèle synthétique) » sur le dashboard.
6. **Étape 6 — Tests automatisés :** tester la causalité des features, le retour `None` avec `2` mesures ou données obsolètes/absentes, le retour d'un flottant valide avec un historique continu simulé, et la non-régression de toute la suite `DHT`.
