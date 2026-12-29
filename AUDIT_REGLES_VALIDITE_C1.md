# AUDIT_REGLES_VALIDITE_C1 — Audit des intervalles temporels et règles de validité C1

Audit technique complémentaire en lecture seule préparatoire à l'intégration Django du modèle C1 (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`).

> **Périmètre et restrictions respectés :** lecture seule uniquement ; aucun fichier existant modifié, aucun réentraînement, aucune interpolation, aucune modification du CSV, de [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3), des migrations, de l'API ou du dashboard, aucun seuil numérique inventé et aucun commit/push.

---

## 1. Les quatre fréquences utilisées pendant l'entraînement

- Dans [DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py#L6-L7) et [DHT/ml/rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) :
  - `FREQUENCIES_MINUTES = (1, 5, 10, 20)` (`1`, `5`, `10` et `20` minutes).
  - `DEFAULT_FREQUENCY_MINUTES = 20`.
- Dans [DHT/ml_train_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_train_c1.py#L70-L89) : chaque fréquence reçoit exactement `25 %` du poids total d'entraînement (`sample_weight`), vérifié dans [AUDIT_FINAL_IA_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FINAL_IA_C1.md).

---

## 2. Sélection des observations dans `build_frequency_samples()`

Dans [DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py#L52-L119) :
1. `validate_raw_dataframe(raw_df)` vérifie que les timestamps sont uniques, triés et à **pas strictement constant de `60 s`** (`STEP_SECONDS = 60`).
2. `build_frequency_samples(validated_df, freq_minutes)` exécute `sampled = validated_df.iloc[::freq_minutes]`, sélectionnant une ligne réelle exactement toutes les `freq_minutes` minutes, sans interpolation ni tolérance.
3. L'instant précédent est `prev_ts = sampled["Timestamp"].shift(1)`, donnant `dt_minutes = (sampled["Timestamp"] - prev_ts).dt.total_seconds() / 60.0`.
4. **Constat vérifié sur le jeu complet d'entraînement :** la variable `dt_minutes` ne prend **exclusivement que les 4 valeurs discrètes exactes** : `[1.0, 5.0, 10.0, 20.0]`.

---

## 3. Calcul de `dt_minutes` et des dérivées dans `compute_c1_features_from_pair()`

Dans [DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py#L28-L49), à partir de deux mesures réelles `(prev_ts, prev_temp, prev_hum)` et `(curr_ts, curr_temp, curr_hum)` :
- `dt_minutes = (pd.Timestamp(curr_ts) - pd.Timestamp(prev_ts)).total_seconds() / 60.0` ;
- Contrôle unique présent dans la fonction : `if dt_minutes <= 0: raise ValueError(...)` ;
- Dérivées calculées :
  - `temp_delta = float(curr_temp) - float(prev_temp)`
  - `hum_delta = float(curr_hum) - float(prev_hum)`
  - `temp_rate_per_min = temp_delta / dt_minutes`
  - `hum_rate_per_min = hum_delta / dt_minutes`
- Ordre des `9` variables retournées : `temperature_t`, `humidity_t`, `hour`, `minute`, `dt_minutes`, `temp_delta`, `hum_delta`, `temp_rate_per_min`, `hum_rate_per_min`.

---

## 4. Intervalles acceptés techniquement par le code vs entraînés par le modèle

### 4.1 Ce que permet techniquement le code
- `compute_c1_features_from_pair()` et `RandomForestRegressor.predict()` ne restreignent **pas** `dt_minutes` aux quatre entiers `{1, 5, 10, 20}` : **tout flottant continu `dt_minutes > 0`** est techniquement accepté en entrée et produit un `float`.

### 4.2 Ce qui a été réellement appris par la forêt (inspection directe de `rf_temp_15m_c1.joblib`)
- **Importances des variables dans le modèle entraîné :**
  - `temperature_t` (`0.6246`), `temp_delta` (`0.2283`), `temp_rate_per_min` (`0.0451`), `hour` (`0.0345`), `humidity_t` (`0.0257`), `minute` (`0.0160`), `dt_minutes` (`0.0142`), `hum_delta` (`0.0061`), `hum_rate_per_min` (`0.0055`).
- **Seuils de coupure exacts des 100 arbres sur `dt_minutes` :** **`[3.0, 5.5, 7.5, 12.5, 15.0]`** (points milieux entre `1`, `5`, `10` et `20` min).
- **Plages des dérivées normalisées observées à l'entraînement :**
  - `temp_rate_per_min ∈ [-0.232, +0.527]` °C/min ;
  - `hum_rate_per_min ∈ [-12.84, +10.91]` %/min.

---

## 5. Fréquences exactes ou plages de tolérance ?

- **Pendant l'entraînement et l'évaluation (`RESULTATS_IA_C1.md` / `AUDIT_FINAL_IA_C1.md`) :** les 4 fréquences sont des **intervalles strictement exacts** (`1.0`, `5.0`, `10.0`, `20.0` min à la seconde près), sans aucune tolérance ni gigue temporelle.
- **En exploitation réelle Django (`POST /post/` avec `auto_now_add=True`) :** la latence réseau, la boucle ESP8266 et le temps de traitement créent inévitablement un léger décalage de quelques secondes (ou des valeurs comme `4.16 min` observées entre les deux mesures actuelles de `db.sqlite3`). Une règle d'égalité stricte `dt_minutes in {1, 5, 10, 20}` rejetterait la quasi-totalité des mesures réelles.

---

## 6. Comportement techniquement justifié pour les intervalles non couverts

1. **`dt_minutes <= 0` :**
   - Mathématiquement impossible (`ZeroDivisionError` ou inversion chronologique) → **rejet obligatoire** (`prediction_15m = None`).
2. **`dt_minutes` très faible (très inférieur à `1 min`, jamais entraîné) :**
   - Même un faible bruit de quantification du capteur DHT11 sur quelques secondes fait diverger `temp_delta / dt_minutes` et `hum_delta / dt_minutes` bien au-delà du domaine appris (`[-0.232, +0.527]` °C/min) → **une borne basse positive est techniquement justifiée** pour écarter les rafales/doublons quasi simultanés.
3. **`dt_minutes` intermédiaire dans `(1, 20)` hors `{5, 10}` :**
   - Les arbres orientent `dt_minutes` vers la classe apprise la plus proche via les seuils `[3.0, 5.5, 7.5, 12.5, 15.0]` et exploitent `temp_rate_per_min` normalisé par `dt_minutes`. Cela reste cohérent mécaniquement, avec la limite que **la précision n'a été mesurée sur Test que pour `1`, `5`, `10` et `20` min**.
4. **`dt_minutes` supérieur à `20 min` (hors enveloppe supérieure entraînée) :**
   - Au-delà de `20 min`, la variable `dt_minutes` sature dans le régime `> 15.0` (`20 min`), mais `temp_delta` (`22.83 %` d'importance dans la forêt) accumule une variation sur une durée plus longue que `20 min` tout en ignorant d'éventuelles excursions intermédiaires → **une borne haute finie est techniquement justifiée** (les deux dernières mesures étant alors trop éloignées pour former une pente fiable à `+15 min`).

---

## 7. Conséquences d'une mesure ancienne ou d'un capteur silencieux

1. **Affichage d'une prédiction obsolète comme temps réel :** sans contrôle d'ancienneté de la dernière mesure (`now - m_curr.recorded_at`), le modèle continuerait de prédire `T(t_last + 15 min)` alors que l'instant `t_last + 15 min` est déjà largement dépassé (cas concret actuel dans `db.sqlite3` où les `2` mesures datent du `12/11/2026`).
2. **Dérive lors de la reprise d'émission :** après une coupure prolongée, la première nouvelle mesure reçue donne un `dt_minutes` égal à toute la durée de la coupure (donc inutilisable pour estimer la pente thermique instantanée) tant qu'une seconde mesure récente n'a pas été reçue.
3. **Neutralité sans seuil arbitraire :** le cahier des charges initial ne fixe aucun délai d'obsolescence chiffré ; aucun nombre arbitraire n'est donc posé dans cet audit.

---

## 8. Séparation des exigences, des limites démontrées et des décisions requises

### A. Exigences du cahier des charges initial
- Surveillance de température entre `2` et `8 °C`.
- Prédiction Random Forest à `+15 minutes` (Python, Pandas, Scikit-learn, dataset synthétique 43 200 lignes adapté aux données réelles, rôle complémentaire au monitoring).
- Fréquence d'envoi des mesures configurable avec `20 minutes` par défaut.
- Dashboard opérationnel non bloqué par l'IA.
*(Le cahier des charges ne spécifie ni seuil numérique d'ancienneté, ni tolérance autour des fréquences, ni plage exacte de `dt_minutes`.)*

### B. Limites démontrées par le code et l'entraînement
- Domaine strict appris pour `dt_minutes` : `{1.0, 5.0, 10.0, 20.0}` exacts (coupures d'arbres `[3.0, 5.5, 7.5, 12.5, 15.0]`).
- Domaine thermique appris : `[3.3, 11.762] °C` (`0` point `< 2 °C`), synthétique, sans `Ambient_Temp`, `Door_Status`, `Compressor` ni `Power_Status`.
- Pas d'évaluation mesurée sur des intervalles hors `{1, 5, 10, 20}` min ni sous gigue.
- `compute_c1_features_from_pair` seul ne bloque que `dt_minutes <= 0` et ne vérifie pas l'obsolescence.

### C. Règles techniquement justifiées pour l'intégration Django
1. Récupérer les `2` dernières mesures réelles du réfrigérateur dans `Measurement` (sans interpolation, sans filtre `range`).
2. Toujours retourner `None` (`prediction_15m: null`) sans bloquer `/api/dashboard/` si modèle absent/invalide, `< 2` mesures, valeurs non finies ou `dt_minutes <= 0`.
3. Appliquer un garde-fou d'ancienneté maximale sur la dernière mesure (`now - m_curr.recorded_at`).
4. Appliquer un garde-fou sur `dt_minutes` (`[dt_min, dt_max]`) afin d'éviter la divergence numérique pour `dt → 0` et les pentes hors domaine après une longue coupure.

### D. Décisions qui restent à prendre par l'utilisateur
1. **Politique sur `dt_minutes` et valeurs de `[dt_min, dt_max]` :** autoriser la plage continue `[dt_min, dt_max]` (adaptée à la gigue réseau réelle et multi-fréquences) ou des fenêtres autour de `{1, 5, 10, 20}` min, et valider les bornes exactes `dt_min` et `dt_max`.
2. **Seuil maximal d'ancienneté** de la dernière mesure (`now - m_curr.recorded_at`) avant retour `null`.
3. **Artefact cible** (`DHT/ml/rf_temp_15m_c1.joblib` vs remplacement de `DHT/ml/rf_temp_15m.joblib`), confirmation de `MEASUREMENT_INTERVAL_MINUTES = 20` dans `projet/settings.py`, et arrondi JSON éventuel de `prediction_15m`.

---

## Conclusion

**PRÊT POUR VALIDATION** — Les contraintes exactes d'entraînement, le comportement réel des arbres sur `dt_minutes`, les règles de rejet techniquement justifiées et les décisions restantes à valider sont clairement établis.
