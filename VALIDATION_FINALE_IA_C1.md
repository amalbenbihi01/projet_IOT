# VALIDATION_FINALE_IA_C1 — Validation technique du plan C1

Vérification technique complète de [PLAN_FINAL_IA_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/PLAN_FINAL_IA_C1.md) par contrôle direct sur les données de `cold_chain (1).csv` et l'architecture réelle du projet (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`).

> **Statut :** Validation documentaire uniquement. Aucun code créé, aucun fichier existant modifié, aucun réentraînement exécuté, aucune migration, et [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) ainsi que `cold_chain (1).csv` inchangés.

---

## 1. Vérification des 9 variables (formules, ordre et causalité)

À partir de deux mesures réelles consécutives $(t_{\text{prev}}, T_{\text{prev}}, H_{\text{prev}})$ et $(t, T_t, H_t)$ d'un même réfrigérateur (avec $\Delta t = (t - t_{\text{prev}}).\text{total\_seconds}() / 60.0 > 0$) :

| Rang | Nom | Formule exacte | Instant des données utilisées | Fuite temporelle |
| --- | --- | --- | --- | --- |
| 1 | `temperature_t` | $T_t$ | $t$ | Aucune ($\le t$) |
| 2 | `humidity_t` | $H_t$ | $t$ | Aucune ($\le t$) |
| 3 | `hour` | `t.hour` | $t$ | Aucune ($\le t$) |
| 4 | `minute` | `t.minute` | $t$ | Aucune ($\le t$) |
| 5 | `dt_minutes` | $(t - t_{\text{prev}}).\text{total\_seconds}() / 60.0$ | $\{t_{\text{prev}}, t\}$ | Aucune ($t_{\text{prev}} < t$) |
| 6 | `temp_delta` | $T_t - T_{\text{prev}}$ | $\{t_{\text{prev}}, t\}$ | Aucune ($t_{\text{prev}} < t$) |
| 7 | `hum_delta` | $H_t - H_{\text{prev}}$ | $\{t_{\text{prev}}, t\}$ | Aucune ($t_{\text{prev}} < t$) |
| 8 | `temp_rate_per_min` | $(T_t - T_{\text{prev}}) / \text{dt\_minutes}$ | $\{t_{\text{prev}}, t\}$ | Aucune ($t_{\text{prev}} < t$) |
| 9 | `hum_rate_per_min` | $(H_t - H_{\text{prev}}) / \text{dt\_minutes}$ | $\{t_{\text{prev}}, t\}$ | Aucune ($t_{\text{prev}} < t$) |

- **Verdict :** Ordre fixe conforme, formules exactes, toutes strictement causales ($\le t$). Aucune des 4 colonnes absentes de Django (`Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status`) n'est utilisée.

---

## 2. Vérification de la cible (`t + 15 minutes`)

- Dans `cold_chain (1).csv` (`43 200` lignes à pas strictement constant de `60 s` du `2026-01-01 00:00:00` au `2026-01-30 23:59:00`), chaque échantillon sélectionné à l'instant $t$ reçoit pour cible la température réelle lue exactement à `Timestamp == t + 15 minutes`.
- Les échantillons sans cible exacte dans le CSV (`t > 2026-01-30 23:44:00`) et le premier point sans mesure précédente (`2026-01-01 00:00:00`) sont exclus sans imputation.
- **Verdict :** Correspondance exacte à `t + 15 min` vérifiée sur `100 %` des échantillons conservés.

---

## 3. Démonstration mathématique de non-chevauchement des découpages

### 3.1 Condition nécessaire et suffisante sur les observations brutes
Pour tout échantillon indexé par $t$ et issu d'une fréquence $f \in \{1, 5, 10, 20\}$ :
- L'ensemble des instants bruts utilisés pour ses **variables d'entrée** est $\{t - f,\, t\}$, dont la borne inférieure minimale sur toutes les fréquences est $t - \max(f) = t - 20\text{ min}$.
- L'instant brut utilisé pour sa **cible** est $t + 15\text{ min}$.

Pour qu'un bloc $A$ ($t \le T_A^{\max}$) et le bloc suivant $B$ ($t \ge T_B^{\min}$) ne partagent **aucune observation brute** (ni en entrée ni en cible), il faut et il suffit que :

$$T_A^{\max} + 15\text{ min} < T_B^{\min} - 20\text{ min} \iff T_B^{\min} - T_A^{\max} > 35\text{ min}$$

### 3.2 Vérification numérique exacte sur `cold_chain (1).csv`

| Bloc | Plage de $t$ | Nombre de lignes | Plus ancienne obs. brute (`prev_ts`) | Plus récente obs. brute (`target_ts`) |
| --- | --- | --- | --- | --- |
| **Train** | `2026-01-01 00:01:00` → `2026-01-21 23:59:00` | `40 820` | `2026-01-01 00:00:00` | `2026-01-22 00:14:00` |
| **Validation** | `2026-01-22 00:36:00` → `2026-01-26 12:00:00` | `8 702` | `2026-01-22 00:20:00` | `2026-01-26 12:15:00` |
| **Test** | `2026-01-26 12:36:00` → `2026-01-30 23:44:00` | `8 679` | `2026-01-26 12:20:00` | `2026-01-30 23:59:00` |

- **Frontière Train → Validation :**
  - Écart en $t$ : `00:36:00 - 23:59:00 = 37 min > 35 min`.
  - Écart sur les observations brutes : `2026-01-22 00:20:00` − `2026-01-22 00:14:00` = **`+6 minutes` strictement positives** (`0` observation brute partagée).
- **Frontière Validation → Test :**
  - Écart en $t$ : `12:36:00 - 12:00:00 = 36 min > 35 min`.
  - Écart sur les observations brutes : `2026-01-26 12:20:00` − `2026-01-26 12:15:00` = **`+5 minutes` strictement positives** (`0` observation brute partagée).
- **Verdict :** Non-chevauchement démontré mathématiquement et vérifié empiriquement sur les timestamps exacts.

---

## 4. Vérification de la pondération (`sample_weight`) sur Train uniquement

Calcul vérifié **exclusivement sur les `40 820` lignes de Train** selon $w_f = \frac{N_{\text{train}}}{4 \times N_f}$ :

| Fréquence | Effectif Train ($N_f$) | Poids unitaire ($w_f$) | Somme des poids ($\sum w$) | Part du poids total |
| --- | --- | --- | --- | --- |
| **1 min** | `30 239` | `0.337478` | `10 205.0` | **`25.0000 %`** |
| **5 min** | `6 047` | `1.687614` | `10 205.0` | **`25.0000 %`** |
| **10 min** | `3 023` | `3.375786` | `10 205.0` | **`25.0000 %`** |
| **20 min** | `1 511` | `6.753805` | `10 205.0` | **`25.0000 %`** |
| **Total Train** | **`40 820`** | Moyenne `= 1.0000` | **`40 820.0`** | **`100.0000 %`** |

- **Verdict :** Les poids ne dépendent ni de Validation ni de Test, chaque fréquence représente exactement `25 %` de la masse d'entraînement, et `RandomForestRegressor.fit(..., sample_weight=...)` les prend directement en charge.

---

## 5. Représentation des 4 fréquences et fréquence par défaut (20 min)

| Fréquence | Train | Validation | Test | Total utilisable |
| --- | --- | --- | --- | --- |
| **1 min** | `30 239` | `6 445` | `6 429` | `43 113` *(+71 dans les tampons)* |
| **5 min** | `6 047` | `1 289` | `1 285` | `8 621` |
| **10 min** | `3 023` | `645` | `643` | `4 311` |
| **20 min (défaut)** | `1 511` | `323` | `322` | `2 156` |

- Les 4 fréquences sont toutes présentes dans Train, Validation et Test.
- La fréquence par défaut du système reste fixée à **20 minutes**.

---

## 6. Rôle exact de `MEASUREMENT_INTERVAL_MINUTES` et point de configuration

- **Constat dans l'architecture existante :** Django est le **serveur récepteur** (`POST /post/` dans [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py)), tandis que l'envoi périodique des mesures est déclenché côté **capteur ESP8266** (ou futur simulateur). L'API actuelle ne possède pas d'endpoint de configuration distante des capteurs (`POST /post/` ne renvoie que `id`, `temperature`, `humidity`, `date`).
- **Par conséquent :** `MEASUREMENT_INTERVAL_MINUTES` dans Django **ne contrôle pas directement** le temporisateur matériel de l'ESP8266 (qui doit être configuré à `20 minutes` par défaut dans le code/config du capteur).
- **Utilité côté Django et emplacement approprié :**
  - Emplacement unique dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py) (`MEASUREMENT_INTERVAL_MINUTES = int(os.environ.get("MEASUREMENT_INTERVAL_MINUTES", 20))`, valeur par défaut `20`), avec clé indicative dans `.env.example` si souhaité.
  - Sert de **référence nominale** côté backend (notamment pour documenter la fréquence attendue et, si tu le valides, calibrer les garde-fous d'obsolescence du service IA sans dupliquer la constante).

---

## 7. Conditions d'inférence avec les deux dernières mesures réelles

Avec les **2 dernières mesures réelles** $(m_{\text{prev}}, m_{\text{latest}})$ d'un réfrigérateur extraites de `Measurement` (`order_by("-recorded_at", "-id")[:2]`), une prédiction n'est techniquement possible que si **toutes** les conditions suivantes sont réunies :
1. L'artefact `.joblib` existe, se charge sans erreur et ses `feature_names` correspondent exactement aux 9 features C1.
2. Au moins **2 mesures réelles** existent pour le réfrigérateur sélectionné (aucune interpolation ni duplication).
3. `dt_minutes = (m_latest.recorded_at - m_prev.recorded_at).total_seconds() / 60.0 > 0` (empêche une division par zéro ou une inversion temporelle).
4. Les garde-fous de validité temporelle (obsolescence et plage `dt_minutes`) sont satisfaits.
5. Si une condition échoue ou en cas d'exception, retourner `None` (`prediction_15m: null`) sans bloquer `GET /api/dashboard/`.

---

## 8. Règles indispensables vs décisions nécessitant ta validation (obsolescence & `dt_minutes`)

Le cahier des charges **ne fixe aucune valeur chiffrée** pour l'ancienneté maximale ni pour la plage de `dt_minutes`. Aucune valeur arbitraire n'est donc imposée ici :

### A. Règles techniques indispensables (principe requis)
1. **Contrôle d'ancienneté de la dernière mesure :** obligatoire pour éviter d'afficher une prédiction « à +15 min » basée sur des mesures arrêtées depuis des heures ou des jours (comme les `2` mesures actuelles du `12/11/2026` dans `db.sqlite3`).
2. **Contrôle de l'intervalle `dt_minutes` entre les 2 dernières mesures :**
   - Borne basse strictement positive indispensable pour éviter l'explosion numérique de `(T_t - T_prev) / dt_minutes` si deux trames arrivent à 1 seconde d'écart.
   - Borne haute indispensable pour éviter de calculer une vitesse sur un capteur resté hors ligne plusieurs heures/jours.

### B. Décisions numériques nécessitant ta validation explicite avant implémentation
1. **Seuil maximal d'ancienneté de la dernière mesure** (`now - m_latest.recorded_at`) au-delà duquel `prediction_15m` retourne `null` (ex. à définir par rapport à `MEASUREMENT_INTERVAL_MINUTES = 20`, comme `40 min` / `60 min`, ou une autre durée que tu souhaites).
2. **Plage valide pour `dt_minutes`** entre les deux dernières mesures (ex. borne basse `>= 0.5 min` ou `>= 1 min`, et borne haute `<= 40 min` ou `<= 60 min`, sachant que le modèle a été entraîné sur `dt_minutes ∈ [1, 20]`).
3. **Validation globale du plan C1** (9 variables, pondération `25 %` par fréquence, fréquence par défaut `20 min` dans `projet/settings.py`) pour autoriser le réentraînement et l'intégration Django.
