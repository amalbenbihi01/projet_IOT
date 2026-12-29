# CORRECTION_SPLIT_TEMPOREL_C1 — Correction et preuve du découpage temporel C1

Correction rigoureuse du découpage chronologique Train / Validation / Test pour le protocole multi-fréquences C1 sur `C:\Users\pc\Downloads\cold_chain (1).csv`.

> **Statut :** Analyse et correction documentaire uniquement. Aucun code applicatif modifié, aucun entraînement exécuté, aucun artefact régénéré, aucune migration, et [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) ainsi que `cold_chain (1).csv` inchangés.

---

## 1. Erreurs identifiées dans l'audit et le plan précédents

L'examen des règles de construction des échantillons dans [AUDIT_FAISABILITE_IA_MULTI_FREQUENCES.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FAISABILITE_IA_MULTI_FREQUENCES.md), [PLAN_FINAL_IA_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/PLAN_FINAL_IA_C1.md) et [VALIDATION_FINALE_IA_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/VALIDATION_FINALE_IA_C1.md) met en évidence deux anomalies :

### 1.1 Erreur principale : séparation brute inférieure à 35 minutes
Un échantillon C1 indexé par l'horodatage $t$ et issu d'une fréquence $F \in \{1, 5, 10, 20\}\text{ min}$ consomme **trois observations brutes réelles** :
1. La mesure historique précédente : `prev_ts` $= t - F$ (jusqu'à $t - 20\text{ min}$ pour $F = 20$) ;
2. La mesure courante : `curr_ts` $= t$ ;
3. La cible future : `target_ts` $= t + 15\text{ min}$.

Or, les documents précédents ont appliqué l'écart de `35 minutes` (`36` ou `37 min`) **entre les index $t$ des ensembles** (`t_B_min - t_A_max`), et **non entre les observations brutes réellement consommées** (`min(raw_B) - max(raw_A)`). Conséquence mesurée sur le dataset :

| Transition | Ancienne frontière en $t$ | Écart en $t$ | Dernière obs. brute de $A$ (`target_ts`) | Première obs. brute de $B$ (`prev_ts`) | **Écart réel entre obs. brutes** | Conformité `> 35 min` |
| --- | --- | --- | --- | --- | --- | --- |
| **Audit Train → Val** | `01-22 00:00` → `01-22 00:36` | `36 min` | `2026-01-22 00:15:00` | `2026-01-22 00:20:00` | **`5 minutes`** | **Non** |
| **Plan Train → Val** | `01-21 23:59` → `01-22 00:36` | `37 min` | `2026-01-22 00:14:00` | `2026-01-22 00:20:00` | **`6 minutes`** | **Non** |
| **Audit/Plan Val → Test** | `01-26 12:00` → `01-26 12:36` | `36 min` | `2026-01-26 12:15:00` | `2026-01-26 12:20:00` | **`5 minutes`** | **Non** |

Bien qu'il n'y ait pas eu d'intersection exacte, les ensembles restaient séparés par seulement **5 à 6 minutes** sur les observations brutes (au lieu de **> 35 minutes** exigés).

### 1.2 Erreur secondaire : incohérence de borne et d'effectifs Train
- L'audit [AUDIT_FAISABILITE_IA_MULTI_FREQUENCES.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_FAISABILITE_IA_MULTI_FREQUENCES.md) utilisait `<= 2026-01-22 00:00:00` (`40 824` lignes en Train).
- [PLAN_FINAL_IA_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/PLAN_FINAL_IA_C1.md) a changé la borne en `<= 2026-01-21 23:59:00` (`40 820` lignes en Train), tout en conservant `40 824` et les effectifs par fréquence (`30 229 / 6 046 / 3 023 / 1 512`) issus des découpages individuels dans sa section sur la pondération.

---

## 2. Calcul corrigé des frontières et des tampons

### 2.1 Règle mathématique pour garantir `sep_brute > 35 min`
Pour un ensemble $A$ borné supérieurement par $T_A^{\max}$ et l'ensemble suivant $B$ borné inférieurement par $T_B^{\min}$, avec $F_{\max} = 20\text{ min}$ et l'horizon cible $H = 15\text{ min}$ :
- La plus récente observation brute utilisable par $A$ est au plus :
  $$r_A^{\max} \le T_A^{\max} + H = T_A^{\max} + 15\text{ min}$$
- La plus ancienne observation brute utilisable par $B$ est au moins :
  $$r_B^{\min} \ge T_B^{\min} - F_{\max} = T_B^{\min} - 20\text{ min}$$

Pour garantir une séparation stricte **supérieure à 35 minutes entre observations brutes** ($r_B^{\min} - r_A^{\max} > 35\text{ min}$) quelle que soit la phase d'échantillonnage :

$$(T_B^{\min} - 20\text{ min}) - (T_A^{\max} + 15\text{ min}) > 35\text{ min} \iff T_B^{\min} - T_A^{\max} > 70\text{ min}$$

Comme le pas du dataset est de `1 minute`, l'écart minimal suffisant sur les index $t$ est :

$$T_B^{\min} - T_A^{\max} \ge 71\text{ min}$$

*(Ce qui correspond à une zone tampon exclue de `70 minutes` sur les index $t$, garantissant mathématiquement au moins `36 min > 35 min` entre toute observation brute de $A$ et toute observation brute de $B$.)*

### 2.2 Nouvelles frontières retenues

| Bloc | Condition sur `Timestamp` ($t$) | Plage réelle de $t$ | Fenêtre réelle des observations brutes |
| --- | --- | --- | --- |
| **Train** | `t <= 2026-01-21 23:59:00` | `2026-01-01 00:01:00` → `2026-01-21 23:59:00` | `2026-01-01 00:00:00` → `2026-01-22 00:14:00` |
| **Tampon 1 (exclu)** | `2026-01-22 00:00:00 .. 01:09:00` | `70 min` exclues sur $t$ | Observations `00:15 .. 00:59` jamais partagées |
| **Validation** | `2026-01-22 01:10:00 <= t <= 2026-01-26 12:00:00` | `2026-01-22 01:10:00` → `2026-01-26 12:00:00` | `2026-01-22 01:00:00` → `2026-01-26 12:15:00` |
| **Tampon 2 (exclu)** | `2026-01-26 12:01:00 .. 13:10:00` | `70 min` exclues sur $t$ | Observations `12:16 .. 12:59` jamais partagées |
| **Test** | `t >= 2026-01-26 13:11:00` | `2026-01-26 13:11:00` → `2026-01-30 23:44:00` | `2026-01-26 13:00:00` → `2026-01-30 23:59:00` |

---

## 3. Preuves de non-chevauchement et séparation > 35 minutes

Contrôle direct par ensembles exacts $R_S = \bigcup_{i \in S} \{\text{prev\_ts}_i,\, t_i,\, \text{target\_ts}_i\}$ sur les `58 297` échantillons C1 valides extraits de `cold_chain (1).csv` :

| Paire d'ensembles | Intersection brute $\lvert R_A \cap R_B \rvert$ | Écart sur index $t$ ($T_B^{\min} - T_A^{\max}$) | Écart exact entre observations brutes ($\min(R_B) - \max(R_A)$) | Verdict `> 35 min` |
| --- | --- | --- | --- | --- |
| **Train vs Validation** | **`0`** (`∅`) | `71 min` | `01:00:00 - 00:14:00 =` **`46 minutes`** | **Validé** (`> 35 min`) |
| **Validation vs Test** | **`0`** (`∅`) | `71 min` | `13:00:00 - 12:15:00 =` **`45 minutes`** | **Validé** (`> 35 min`) |
| **Train vs Test** | **`0`** (`∅`) | `6 552 min` | `26/01 13:00 - 22/01 00:14 =` **`6 526 minutes`** | **Validé** (`> 35 min`) |

**Conclusion de la preuve :** aucune mesure brute (ni `prev_ts`, ni `t`, ni `target_ts`) n'est partagée entre Train, Validation et Test, et la distance temporelle minimale entre observations brutes de deux ensembles distincts est d'au moins **45 minutes** (`> 35 min`).

---

## 4. Nouveaux effectifs par ensemble et par fréquence

Sur `58 297` échantillons utilisables au total (`189` échantillons exclus dans les deux zones tampons de `70 min`, soit `0.32 %`) :

| Fréquence | Train (`70.02 %`) | Plage $t$ / obs. brutes Train | Validation (`14.85 %`) | Plage $t$ / obs. brutes Validation | Test (`14.81 %`) | Plage $t$ / obs. brutes Test |
| --- | --- | --- | --- | --- | --- | --- |
| **1 min** | **`30 239`** | `01/01 00:01..21/01 23:59` (`00:00..00:14`) | **`6 411`** | `22/01 01:10..26/01 12:00` (`01:09..12:15`) | **`6 394`** | `26/01 13:11..30/01 23:44` (`13:10..23:59`) |
| **5 min** | **`6 047`** | `01/01 00:05..21/01 23:55` (`00:00..00:10`) | **`1 283`** | `22/01 01:10..26/01 12:00` (`01:05..12:15`) | **`1 278`** | `26/01 13:15..30/01 23:40` (`13:10..23:55`) |
| **10 min** | **`3 023`** | `01/01 00:10..21/01 23:50` (`00:00..00:05`) | **`642`** | `22/01 01:10..26/01 12:00` (`01:00..12:15`) | **`639`** | `26/01 13:20..30/01 23:40` (`13:10..23:55`) |
| **20 min (défaut)** | **`1 511`** | `01/01 00:20..21/01 23:40` (`00:00..23:55`) | **`321`** | `22/01 01:20..26/01 12:00` (`01:00..12:15`) | **`320`** | `26/01 13:20..30/01 23:40` (`13:00..23:55`) |
| **Total ensemble** | **`40 820`** | `30 255` obs. brutes uniques | **`8 657`** | `6 429` obs. brutes uniques | **`8 631`** | `6 411` obs. brutes uniques |

- **Présence des 4 fréquences :** vérifiée dans Train, Validation et Test.
- **Excursions `> 8 °C` à `20 min` (entrée / cible) :** `23 / 25` en Train, `7 / 7` en Validation, `2 / 2` en Test (toutes conservées hors tampons).

---

## 5. Conséquences sur la pondération (`sample_weight`)

1. La borne supérieure de Train reste fixée à `2026-01-21 23:59:00` (`40 820` lignes) ; les effectifs de Validation (`8 657`) et de Test (`8 631`) n'entrent jamais dans le calcul des poids.
2. Les poids calculés **uniquement sur Train** avec $w_f = \frac{N_{\text{train}}}{4 \times N_f}$ corrigent définitivement les valeurs approximatives héritées de `40 824` dans [PLAN_FINAL_IA_C1.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/PLAN_FINAL_IA_C1.md) :

| Fréquence | Effectif réel Train ($N_f$) | Poids exact ($w_f$) | Somme des poids ($\sum w$) | Part de Train |
| --- | --- | --- | --- | --- |
| **1 min** | `30 239` | `0.337478` | `10 205.0000` | **`25.0000 %`** |
| **5 min** | `6 047` | `1.687614` | `10 205.0000` | **`25.0000 %`** |
| **10 min** | `3 023` | `3.375786` | `10 205.0000` | **`25.0000 %`** |
| **20 min** | `1 511` | `6.753805` | `10 205.0000` | **`25.0000 %`** |
| **Total Train** | **`40 820`** | Moyenne `= 1.0000` | **`40 820.0000`** | **`100.0000 %`** |

---

## 6. Indépendance stricte du jeu de Test

1. **Séparation temporelle et brute :** Test (`>= 2026-01-26 13:11:00`) est postérieur à Validation avec `45 minutes` d'écart sur les observations brutes (`0` point partagé) et à Train avec `6 526 minutes`.
2. **Protocole de sélection des hyperparamètres :**
   - L'apprentissage (`fit` + calcul des `sample_weight`) utilise uniquement **Train** (`40 820` lignes).
   - La comparaison des candidats hyperparamètres (`n_estimators`, `max_depth`, `min_samples_leaf`) et le contrôle de l'équilibre inter-fréquences utilisent uniquement **Validation** (`8 657` lignes).
   - **Test** (`8 631` lignes) n'est jamais consulté avant le choix final et ne sert qu'une seule fois à mesurer les métriques finales (`MAE`, `RMSE`, `R²` par fréquence et comparaison à la persistance).
