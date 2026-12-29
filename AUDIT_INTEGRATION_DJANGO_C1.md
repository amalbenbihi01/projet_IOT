# AUDIT_INTEGRATION_DJANGO_C1 — Audit de préparation à l'intégration Django du modèle IA C1

Audit technique strictement en lecture seule visant à préparer l'intégration du modèle `RandomForestRegressor` C1 multi-fréquences dans `/api/dashboard/` (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`).

> **Périmètre et règles respectés :** aucune modification de code, aucune migration, aucun réentraînement, aucune modification de [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) ou de `cold_chain (1).csv`, aucune création de modèle métier ou d'endpoint, aucun commit/push.

---

## 1. Récupération des deux dernières mesures réelles (`Measurement`)

- **Modèle concerné :** `Measurement` dans [DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py#L51-L82), déjà doté de l'index composite `idx_meas_fridge_recorded` sur `["refrigerator", "-recorded_at"]`.
- **Requête recommandée pour un réfrigérateur :**
  ```python
  last_two = list(
      Measurement.objects.filter(refrigerator=refrigerator)
      .only("id", "temperature", "humidity", "recorded_at")
      .order_by("-recorded_at", "-id")[:2]
  )
  ```
- **Ordre et extraction :** si `len(last_two) == 2`, alors `curr = last_two[0]` (la plus récente, cohérente avec `latest` de `DashboardAPIView`) et `prev = last_two[1]` (la mesure réelle immédiatement antérieure du même réfrigérateur).
- **Point d'attention sur les filtres du dashboard :** dans [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L290-L299), `series_qs` est filtré par `range_param` (`1h`, `24h`, `7d`, `30d`, `all`) et limité à `limit`. La lecture des `2` dernières mesures pour l'IA doit interroger **directement** `Measurement.objects.filter(refrigerator=refrigerator)` sans filtre `range` (comme `latest` aux lignes 267-272), afin d'éviter qu'un filtre d'affichage (ex. `1h`) ne masque l'avant-dernière mesure réelle (ex. à `t - 20 min` ou `t - 40 min`).
- **Zéro interpolation :** si `len(last_two) < 2`, aucune mesure artificielle n'est créée ; la prédiction retourne `None` (`prediction_15m: null`).

---

## 2. Champs et types disponibles pour les 9 variables C1

Comparaison entre les entrées attendues par `compute_c1_features_from_pair(...)` ([DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py#L28-L49)) et `Measurement` :

| Donnée nécessaire | Champ `Measurement` | Type Django / Python réel | Variables C1 alimentées |
| --- | --- | --- | --- |
| Température courante / précédente | `temperature` | `FloatField` → `float` | `temperature_t`, `temp_delta`, `temp_rate_per_min` |
| Humidité courante / précédente | `humidity` | `FloatField` → `float` | `humidity_t`, `hum_delta`, `hum_rate_per_min` |
| Horodatages réel courant / précédent | `recorded_at` | `DateTimeField(auto_now_add=True)` → `datetime` aware (`UTC`) | `hour`, `minute`, `dt_minutes`, `temp_rate_per_min`, `hum_rate_per_min` |

- **Compatibilité temporelle :** [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L109-L115) définit `USE_TZ = True` et `TIME_ZONE = 'UTC'`. Les horodatages lus depuis `Measurement` sont des objets `datetime` aware en UTC, directement compatibles avec `pd.Timestamp(...)` et `(curr_dt - prev_dt).total_seconds() / 60.0`.
- **Aucune variable manquante :** les `4` colonnes exclues du CSV (`Ambient_Temp`, `Door_Status`, `Compressor`, `Power_Status`) ne sont ni utilisées par le modèle C1 ni requises en base.

---

## 3. Détermination de la fréquence réelle entre les deux mesures

- La durée réelle entre les deux dernières mesures est calculée dynamiquement :
  $$\text{dt\_minutes} = \frac{(m_{\text{curr}}.\text{recorded\_at} - m_{\text{prev}}.\text{recorded\_at}).\text{total\_seconds}()}{60.0}$$
- Le service d'inférence **ne doit pas supposer** que `dt_minutes` vaut `20` minutes (fréquence nominale) :
  - Si un capteur envoie toutes les `1`, `5`, `10` ou `20` minutes (ou avec une gigue réseau, ex. `20.1 min`), `dt_minutes` reflète l'écart réel observé et normalise automatiquement `temp_rate_per_min` et `hum_rate_per_min`.
  - **Constat concret sur [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) :** les `2` mesures actuellement en base (`id=1` à `2026-11-12T09:05:29.663331Z` et `id=2` à `2026-11-12T09:09:39.210685Z`) présentent un écart réel `dt_minutes ≈ 4.16 min`, différent de `20 min`, et une ancienneté de plusieurs semaines — illustrant la nécessité de règles explicites d'obsolescence et de plage `dt_minutes`.

---

## 4. Compatibilité exacte entre entraînement et inférence

- [DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py) expose déjà :
  - `FEATURE_NAMES` (ordre exact des `9` variables stockées dans `rf_temp_15m_c1.joblib`) ;
  - `compute_c1_features_from_pair(prev_ts, prev_temp, prev_hum, curr_ts, curr_temp, curr_hum)` (équivalence vérifiée avec le pipeline d'entraînement dans [AUDIT_FINAL_IA_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FINAL_IA_C1.md)).
- L'inférence utilisera directement `compute_c1_features_from_pair` puis construira un `pandas.DataFrame([features], columns=feature_names)` avant d'appeler `model.predict(X)` :
  - Garantit l'ordre exact et la présence des noms de colonnes (`feature_names_in_` de Scikit-learn sans `UserWarning`).

---

## 5. Chargement efficace de l'artefact `rf_temp_15m_c1.joblib`

- L'artefact [DHT/ml/rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) pèse `1 867 705` octets (~`1.78 Mo`).
- Pour éviter de relire et décompresser le fichier sur disque à chaque rafraîchissement du dashboard (`GET /api/dashboard/`), le futur module service (`DHT/ml_service.py`) doit mettre en cache l'artefact chargé **au niveau du processus** (cache mémoire protégé par `threading.Lock`, avec fonction d'invalidation/rechargement pour les tests unitaires).
- Vérifier au chargement que l'objet désérialisé est bien un `dict` contenant `"model"` (exposant `.predict`) et `"feature_names"` correspondant aux `9` variables C1 attendues.

---

## 6. Point exact d'intégration dans `/api/dashboard/` et compatibilité UI

- **Endroit unique à brancher :** méthode `DashboardAPIView.get(self, request)` dans [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L246-L321) :
  - Lorsque `refrigerator is None` (ligne 262) : conserver `"prediction_15m": None`.
  - Lorsqu'un réfrigérateur est sélectionné (ligne 319) : remplacer `"prediction_15m": None` par l'appel au service de prédiction (ex. `predict_temperature_15m(refrigerator, latest_measurement=latest)`).
- **Frontend déjà prêt :**
  - Dans [DHT/templates/DHT/dashboard.html](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/templates/DHT/dashboard.html#L82-L89) et [DHT/static/DHT/js/dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js#L218-L231), le bloc KPI `Prédiction IA (+15 min)` gère déjà :
    - `prediction_15m === null` → badge `Indisponible`, texte `Non disponible` ;
    - `prediction_15m` numérique → badge `Active`, valeur formatée `${Number(data.prediction_15m).toFixed(1)} °C`, libellé `Estimation Random Forest à +15 min`.
  - Aucune modification du HTML, CSS ou JavaScript du dashboard n'est nécessaire pour afficher la prédiction.

---

## 7. Gestion des cas dégradés et non-blocage du dashboard

Le service d'inférence doit **toujours** intercepter ses erreurs (`try ... except Exception`, journalisé via `logger`) et retourner `None` (`prediction_15m: null`) sans jamais lever d'exception HTTP vers `DashboardAPIView` dans tous les cas suivants :
1. Réfrigérateur absent ou inactif (`not refrigerator.is_active`) ;
2. Fichier artefact absent, illisible, corrompu ou métadonnées `feature_names` incompatibles ;
3. Exception lors de `joblib.load()` ou `model.predict()` (ou prédiction non finie `NaN`/`inf`) ;
4. Moins de `2` mesures réelles en base pour le réfrigérateur ;
5. Mesures avec valeurs non finies (`math.isfinite`) ou `dt_minutes <= 0` (horodatages identiques ou inversés) ;
6. Mesures ne respectant pas les règles temporelles (obsolescence ou plage `dt_minutes`) qui seront validées par l'utilisateur.

Ainsi, les indicateurs critiques (`latest_measurement`, `status`, `open_incident`, `chart`, `recent_measurements`) et le chargement du dashboard restent **100 % non bloqués** en toutes circonstances.

---

## 8. Vérification des dépendances

Comparaison vérifiée entre [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt) et les paquets réellement installés dans `.venv` :

| Dépendance | Version dans `requirements.txt` | Version installée dans `.venv` | Statut |
| --- | --- | --- | --- |
| `Django` | `6.1.3` | `6.1.3` | Conforme |
| `djangorestframework` | `3.18.3` | `3.18.3` | Conforme |
| `pyTelegramBotAPI` | `4.37.1` | `4.37.1` | Conforme |
| `python-dotenv` | `1.2.4` | `1.2.4` | Conforme |
| `pandas` | `3.1.2` | `3.1.2` | Conforme |
| `scikit-learn` | `1.10.0` | `1.10.0` | Conforme |
| `joblib` | `1.6.0` | `1.6.0` | Conforme |

*(Note : `numpy==2.5.5` est installé dans `.venv` comme dépendance transitive de `pandas` et `scikit-learn`. Aucune nouvelle dépendance n'est requise.)*

---

## 9. Périmètre minimal des fichiers à créer / modifier (hors validation des décisions)

Pour intégrer **uniquement** cette prédiction à +15 min dans Django :
1. **Créer `DHT/ml_service.py` :** service d'inférence encapsulant le cache artefact, la requête des 2 dernières mesures réelles, les garde-fous temporels validés, l'appel à `compute_c1_features_from_pair`, et le retour sécurisé `float | None`.
2. **Modifier [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py)** *(et éventuellement `.env.example` pour la clé indicative)* : centraliser le paramètre `MEASUREMENT_INTERVAL_MINUTES` (défaut `20`), le chemin de l'artefact et les éventuels seuils temporels validés.
3. **Modifier [DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L319) :** appeler `predict_temperature_15m(refrigerator)` dans `DashboardAPIView.get()` pour renseigner `"prediction_15m"`.
4. **Modifier `DHT/tests.py` :** tester le service et `GET /api/dashboard/` (prédiction valide à différentes fréquences réelles, `< 2` mesures, `dt <= 0`, modèle absent/corrompu, cas d'obsolescence/hors plage selon les règles validées, non-blocage du dashboard).

Les fichiers [DHT/ml_features_c1.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_features_c1.py) et [DHT/static/DHT/js/dashboard.js](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/static/DHT/js/dashboard.js) / [dashboard.html](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/templates/DHT/dashboard.html) sont déjà prêts et n'ont pas à être dupliqués ni modifiés.

---

## 10. Limites et points nécessitant une décision explicite avant implémentation

Le cahier des charges initial ne fixe aucun seuil chiffré d'obsolescence ni de tolérance sur `dt_minutes`. Conformément aux règles de l'audit, aucune valeur arbitraire n'est imposée ici ; les décisions suivantes doivent être tranchées par l'utilisateur avant d'écrire `DHT/ml_service.py` :

1. **Seuil d'obsolescence de la dernière mesure (`now - m_curr.recorded_at`) :**
   - *Constat :* sans seuil maximal d'ancienneté, `db.sqlite3` produirait une prédiction « à +15 min » à partir de mesures du `12/11/2026`.
   - *Décision requise :* durée maximale autorisée au-delà de laquelle `prediction_15m` doit retourner `null` (ex. liée à `MEASUREMENT_INTERVAL_MINUTES = 20`).
2. **Plage valide de `dt_minutes` entre les deux dernières mesures :**
   - *Constat :* le modèle C1 a été entraîné sur `dt_minutes ∈ [1, 20]`. Un écart quasi nul (`dt_minutes` très petit) ferait diverger `(T_t - T_prev) / dt_minutes` ; un écart de plusieurs heures/jours calculerait une vitesse thermique non représentative.
   - *Décision requise :* borne basse (`> 0` vs seuil minimal) et borne haute (`dt_max`) autorisées pour accepter une prédiction.
3. **Nom de l'artefact utilisé en production :**
   - *Décision requise :* conserver `DHT/ml/rf_temp_15m_c1.joblib` comme cible par défaut dans `settings.py`, ou remplacer/promouvoir `DHT/ml/rf_temp_15m.joblib` par ce modèle validé lors de l'étape d'intégration.
4. **Arrondi JSON de `prediction_15m` :**
   - *Décision requise :* retourner un flottant arrondi à `2` décimales (ou `1` / brut) dans `/api/dashboard/`.
5. **Limites métier rappelées :** le modèle reste entraîné sur des données synthétiques (`[3.3, 11.762] °C`, `0` point `< 2 °C`, sans variables `Door_Status`/`Ambient_Temp`/`Compressor`/`Power_Status`) et demeure purement indicatif en complément de la surveillance réelle des seuils `2`–`8 °C`.

---

## Conclusion

**PRÊT POUR VALIDATION** — Tous les prérequis techniques (`Measurement`, `DHT/ml_features_c1.py`, `DHT/ml/rf_temp_15m_c1.joblib`, `DashboardAPIView`, frontend ECharts/KPI et dépendances `requirements.txt`) sont vérifiés et compatibles pour une intégration minimale dans Django dès validation des 4 décisions ci-dessus.
