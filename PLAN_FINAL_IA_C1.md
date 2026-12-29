# PLAN_FINAL_IA_C1 — Plan technique définitif du modèle IA multi-fréquences C1

Plan technique définitif pour le réentraînement du modèle `RandomForestRegressor` (prédiction de température à `+15 minutes`) compatible avec une fréquence d'envoi configurable (`20 minutes` par défaut) dans le projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`).

> **Statut :** Planification uniquement. Aucun code applicatif, aucune migration, aucun réentraînement et aucune modification de fichiers existants, de [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) ou de `cold_chain (1).csv`.

---

## 1. Architecture retenue

```text
[Entraînement hors-ligne — cold_chain (1).csv]
  Sélection des lignes réelles aux fréquences {1, 5, 10, 20} min (zéro interpolation)
        │
        ▼
  Calcul des 9 features causales C1 (<= t) + Cible exacte T(t + 15 min)
        │
        ▼
  Split chronologique global par Timestamp (70% / 15% / 15%) avec tampons de 35 min
        │
        ▼
  RandomForestRegressor + sample_weight équilibré par fréquence
        │
        ▼
  Évaluation séparée par fréquence (1, 5, 10, 20 min) vs Persistance
        │
        ▼
  Export DHT/ml/rf_temp_15m.joblib (après validation des métriques)

[Inférence temps réel — Django GET /api/dashboard/]
  2 dernières mesures réelles de Measurement (pour un Refrigerator)
        │
        ▼
  DHT/ml_service.py (vérification ancienneté, dt > 0, calcul des 9 features)
        │
        ├─ données insuffisantes / obsolètes / erreur ──▶ prediction_15m = null
        └─ valide ──▶ prediction_15m = float (°C)
```

---

## 2. Liste et formules des variables (9 features strictement causales)

### 2.1 Paramètres d'entrée bruts
À partir des **2 dernières mesures réelles** consécutives d'un réfrigérateur :
- Mesure précédente : $(t_{\text{prev}}, T_{\text{prev}}, H_{\text{prev}})$
- Mesure courante : $(t, T_t, H_t)$

Uniquement issues de `Timestamp`/`recorded_at`, `Temperature`/`temperature` et `Humidity`/`humidity`. Les colonnes `Ambient_Temp`, `Door_Status`, `Compressor` et `Power_Status` restent **strictement exclues**.

### 2.2 Formules et ordre fixe des 9 variables

| Ordre | Variable | Définition | Formule exacte | Justification |
| --- | --- | --- | --- | --- |
| 1 | `temperature_t` | Température courante (°C) | $T_t$ | État thermique immédiat du réfrigérateur |
| 2 | `humidity_t` | Humidité courante (%) | $H_t$ | Corrélée aux ouvertures de porte / condensation |
| 3 | `hour` | Heure du jour (`0..23`) | `t.hour` | Capture les cycles diurnes (sans `Ambient_Temp`) |
| 4 | `minute` | Minute de l'heure (`0..59`) | `t.minute` | Position horaire fine |
| 5 | `dt_minutes` | Durée réelle entre les 2 mesures (min) | $(t - t_{\text{prev}}).\text{total\_seconds}() / 60.0$ | Indique au modèle la fréquence réelle observée (`1`, `5`, `10`, `20` min) |
| 6 | `temp_delta` | Variation brute de température (°C) | $T_t - T_{\text{prev}}$ | Amplitude de dérive depuis la mesure précédente |
| 7 | `hum_delta` | Variation brute d'humidité (%) | $H_t - H_{\text{prev}}$ | Amplitude de variation d'humidité depuis la mesure précédente |
| 8 | `temp_rate_per_min` | Vitesse thermique normalisée (°C/min) | $(T_t - T_{\text{prev}}) / \text{dt\_minutes}$ | Compare la pente thermique à travers différentes fréquences |
| 9 | `hum_rate_per_min` | Vitesse hygrométrique normalisée (%/min) | $(H_t - H_{\text{prev}}) / \text{dt\_minutes}$ | Compare la vitesse de variation d'humidité à travers les fréquences |

### 2.3 Cible
- **`target_temp_15m` :** température réelle observée exactement à $t + 15\text{ minutes}$ dans `cold_chain (1).csv`.

---

## 3. Pondération équilibrée (`sample_weight`)

### 3.1 Problème corrigé
Sans pondération, `1 min` représente ~74 % des données (`30 229` lignes en Train) contre ~3.7 % pour `20 min` (`1 512` lignes), ce qui dégrade la précision sur `20 min` (la fréquence par défaut du cahier des charges).

### 3.2 Formule et normalisation des poids
Sur le jeu d'**entraînement uniquement** (`Train`, effectif total $N_{\text{train}}$), pour chaque fréquence $f \in \{1, 5, 10, 20\}$ comptant $N_f$ échantillons :

$$w_f = \frac{N_{\text{train}}}{4 \times N_f}$$

- **Propriété de normalisation :**
  - Chaque fréquence reçoit exactement **$25\%$** du poids total ($\sum_{i \in f} w_i = N_f \cdot w_f = \frac{N_{\text{train}}}{4}$).
  - La moyenne globale des poids vaut exactement **$\bar{w} = 1.0$** ($\sum w_i = N_{\text{train}}$).
- **Ordres de grandeur attendus sur Train (`40 824` lignes) :**
  - `1 min` ($30\,229$) : $w_1 \approx 0.338$
  - `5 min` ($6\,046$) : $w_5 \approx 1.688$
  - `10 min` ($3\,023$) : $w_{10} \approx 3.376$
  - `20 min` ($1\,512$) : $w_{20} \approx 6.750$
- **Compatibilité Scikit-learn :** `RandomForestRegressor.fit(X_train, y_train, sample_weight=sample_weights)` accepte nativement `sample_weight`.
- **Contrôle d'équilibre :** vérifier après entraînement que la `MAE` sur Validation/Test à `20 min` s'améliore par rapport au pooling non pondéré (`0.3880 °C`), sans sacrifier `1`, `5` et `10 min`.

---

## 4. Protocole d'entraînement

1. **Construction par fréquence :** pour chaque $f \in \{1, 5, 10, 20\}$, extraire `raw.iloc[::f]` depuis `cold_chain (1).csv`, calculer les 9 features uniquement sur ces lignes sélectionnées, puis associer la cible exacte `Timestamp + 15 min` depuis `raw`.
2. **Séparation chronologique globale par borne temporelle (`Timestamp`) :**
   - **Train (`~70 %`, jours 1 à 21) :** `Timestamp <= 2026-01-21 23:59:00`.
   - **Tampon 1 (`35 min`, exclu) :** `2026-01-22 00:00:00` → `2026-01-22 00:35:00`.
   - **Validation (`~15 %`, jours 22 à 26 matin) :** `2026-01-22 00:36:00` → `2026-01-26 12:00:00`.
   - **Tampon 2 (`35 min`, exclu) :** `2026-01-26 12:01:00` → `2026-01-26 12:35:00`.
   - **Test (`~15 %`, jours 26 après-midi à 30) :** `Timestamp > 2026-01-26 12:35:00` (`≤ 2026-01-30 23:44:00`).
3. **Garantie anti-fuite :**
   - Le tampon de `35 minutes` ($\max(f) + \text{horizon} = 20 + 15$) garantit qu'aucune observation brute utilisée comme `prev` ou `target` d'un bloc ne chevauche un autre bloc, même entre fréquences différentes.
   - `sample_weight` est calculé **uniquement** sur les effectifs de `Train`.
4. **Sélection des hyperparamètres :**
   - Tester une grille simple (`n_estimators`, `max_depth`, `min_samples_leaf`, `random_state=42`) sur `Train`.
   - Sélectionner le meilleur jeu selon la **MAE moyenne équilibrée des 4 fréquences sur Validation** (avec contrôle particulier sur la MAE à `20 min`).
   - Le jeu de **Test** reste strictement isolé jusqu'à l'évaluation finale.

---

## 5. Protocole d'évaluation

1. **Métriques calculées séparément pour `1 min`, `5 min`, `10 min` et `20 min` (plus moyenne macro) :**
   - `MAE` (°C)
   - `RMSE` (°C)
   - `R²`
2. **Comparaison obligatoire à la baseline de persistance ($\hat{T}(t+15) = T_t$) :**
   - Vérifier que le modèle C1 bat nettement la persistance sur **chacune** des 4 fréquences sur le Test.
3. **Vérifications techniques de l'artefact :**
   - Rechargement `joblib` et égalité stricte des prédictions (`np.allclose`), taille du fichier compatible PythonAnywhere, enregistrement des métriques dans `RESULTATS_IA.md`.

---

## 6. Gestion des données réelles (zéro donnée artificielle)

1. Récupérer uniquement les **2 dernières mesures réelles** du réfrigérateur sélectionné dans `Measurement` (`order_by("-recorded_at", "-id")[:2]`).
2. **Aucune donnée artificielle :** aucune interpolation, aucune duplication, aucune valeur future.
3. **Validations strictes avant calcul des features :**
   - Si moins de `2` mesures existent → retourner `None` (`prediction_15m = null`).
   - Si `dt_minutes <= 0` (horodatages identiques ou incohérents) → retourner `None` (empêche toute division par zéro).
   - Si la fréquence réelle observée (`dt_minutes`) diffère de la fréquence configurée (ex. `10 min` au lieu de `20 min`) : tant que `dt_minutes` reste dans le domaine de validité retenu, la formule C1 s'adapte automatiquement grâce à `dt_minutes` et aux vitesses normalisées ; au-delà de la borne maximale de validité → retourner `None`.

---

## 7. Gestion de l'obsolescence (sans inventer de seuil)

- **Pourquoi c'est indispensable :** sans contrôle de l'ancienneté de la dernière mesure (`now - m_latest.recorded_at`) et de l'écart `dt_minutes` entre les deux dernières mesures, des données vieilles de plusieurs semaines (comme les `2` mesures du `12/11/2026` dans `db.sqlite3`) produiraient une prédiction fausse affichée comme « température à +15 min ».
- **Distinction fréquence configurée / intervalle réel :** un capteur configuré à `20 minutes` peut avoir un léger décalage réseau (ex. `20 min 05 s`) ou un échec ponctuel (`40 min`).
- **Règle minimale nécessaire (valeurs exactes à valider par l'utilisateur) :**
  1. Rejeter la prédiction (`null`) si `(now - m_latest.recorded_at)` dépasse un **seuil maximal d'ancienneté** défini en fonction de la fréquence configurée.
  2. Rejeter la prédiction (`null`) si `dt_minutes` sort de l'intervalle `[dt_min, dt_max]` jugé cohérent avec le modèle C1.

---

## 8. Configuration de la fréquence

- **État actuel vérifié :** aucune variable de fréquence d'envoi n'existe actuellement dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py), `.env.example` ni `DHT/*.py`.
- **Emplacement futur proposé (unique, sans redondance) :**
  - Dans `projet/settings.py` :
    `MEASUREMENT_INTERVAL_MINUTES = int(os.environ.get("MEASUREMENT_INTERVAL_MINUTES", 20))`
  - Clé vide optionnelle dans `.env.example` (`MEASUREMENT_INTERVAL_MINUTES=20` ou vide avec défaut `20`).
  - Cette variable servira de référence unique pour le service IA (et pourra aussi être réutilisée plus tard pour le sketch ESP8266 / simulateur).

---

## 9. Étapes d'intégration Django futures (après validation)

1. Mettre à jour [DHT/ml_features.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features.py) pour le format C1 (9 features + `compute_c1_features_from_pair()`).
2. Mettre à jour [DHT/ml_train.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train.py) (sous-échantillonnage `1/5/10/20`, `sample_weight`, split global par `Timestamp` avec tampons `35 min`, évaluation par fréquence) et générer le nouveau `DHT/ml/rf_temp_15m.joblib` après validation des métriques (en mettant à jour [RESULTATS_IA.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/RESULTATS_IA.md)).
3. Ajouter `MEASUREMENT_INTERVAL_MINUTES = 20` (et les seuils d'obsolescence validés) dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py).
4. Créer `DHT/ml_service.py` : chargement mis en cache du `.joblib`, lecture des 2 dernières mesures de `Measurement`, contrôles d'ancienneté et de `dt_minutes`, appel aux 9 features C1, interception de toute erreur → retour `float | None`.
5. Brancher `predict_temperature_15m(refrigerator, latest_measurement=latest)` dans `DashboardAPIView.get()` ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L319)) sans casser ni modifier les autres champs de `/api/dashboard/`.
6. Ajouter les tests unitaires complets dans [DHT/tests.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py) (modèle absent, erreur chargement/prédiction, < 2 mesures, `dt <= 0`, mesures obsolètes, `dt` hors plage, prédiction valide à `20 min` et à `1/5/10 min`, et non-régression des `42` tests existants).

---

## 10. Risques et décisions nécessitant validation explicite

### Risques identifiés
- **Moindre précision inhérente à 20 min :** avec seulement 2 mesures espacées de 20 min (et sans `Door_Status`/`Power_Status`/`Ambient_Temp`), une ouverture de porte survenue à `t - 2 min` reste invisible jusqu'à la trame suivante.
- **Absence de mesures `< 2 °C` dans `cold_chain (1).csv` :** le modèle ne connaît que la plage `[3.3, 11.762] °C`.
- **Statut expérimental :** la prédiction reste purement indicative (complémentaire au monitoring réel).

### Décisions à valider avant d'implémenter
1. **Validation des 9 variables C1 et de la pondération `25 %` par fréquence** (`1`, `5`, `10`, `20 min`).
2. **Validation de la configuration `MEASUREMENT_INTERVAL_MINUTES = 20`** par défaut dans `projet/settings.py`.
3. **Validation explicite des deux seuils garde-fous pour l'obsolescence :**
   - Âge maximal autorisé de la dernière mesure (par exemple en multiple de `MEASUREMENT_INTERVAL_MINUTES`, comme `2 × F = 40 min`, ou une valeur fixe que tu choisiras) ;
   - Plage autorisée pour `dt_minutes` entre les deux dernières mesures (par exemple `[0.5 min, 40 min]` ou `[0.5 min, 2 × F]`) afin d'éviter une division proche de zéro ou une pente calculée sur un capteur arrêté plusieurs jours.
