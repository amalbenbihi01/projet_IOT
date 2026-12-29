# AUDIT_COMPATIBILITE_PYTHON_313 — Vérification de compatibilité Python 3.13 (arrêt suite à absence locale de Python 3.13)

Rapport technique de la **TASK 6** pour le projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`).

> **Fait bloquant initial et respect strict des consignes :** lors de la phase de diagnostic (`py -0p` et `py -3.13 --version`), **Python 3.13 n'est pas installé** sur cette machine Windows. Conformément à la consigne impérative (*« Si Python 3.13 n'est pas installé, NE PAS l'installer automatiquement. Arrêter les tests nécessitant cette version et présenter le résultat »*), aucune installation n'a été effectuée, aucun environnement virtuel Python 3.13 ni dossier `%TEMP%\ColdChain_Python313_Test` n'a été créé, et tous les tests d'exécution sous Python 3.13 ont été arrêtés.

---

## 1. État initial de Python

Commandes de diagnostic exécutées en lecture seule :

- **`py -0p` :**
  - `-V:3.14 *        C:\Python314\python.exe` *(version par défaut)*
  - `-V:3.10          C:\Users\pc\AppData\Local\Programs\Python\Python310\python.exe`
- **`python --version` :** `Python 3.14.0`
- **`.venv\Scripts\python.exe --version` :** `Python 3.14.0`
- **`py -3.13 --version` :** `No suitable Python runtime found`
- **Inspection des répertoires standard (`%LOCALAPPDATA%\Programs\Python`, `C:\Python*`) :** seuls `Python310` et `Python314` existent.

---

## 2. Disponibilité de Python 3.13

- **Statut :** **NON DISPONIBLE localement** (`Python 3.13` absente du système).
- **Remarque sur Python `3.10` :** bien que présent (`Python310`), il est incompatible avec [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt) car `Django==6.1.3`, `scikit-learn==1.10.0`, `numpy==2.5.5` et `scipy==1.18.1` exigent `Python >= 3.12`, et `pandas==3.1.2` / `pyTelegramBotAPI==4.37.1` exigent `Python >= 3.11`.

---

## 3. Environnement virtuel utilisé

- **Environnement Python 3.13 isolé :** **non créé** (exécution arrêtée conformément à l'étape `1` faute de runtime Python `3.13`).
- **Environnement original `.venv` (`Python 3.14.0`) :** conservé **100 % intact** et utilisé uniquement pour des lectures de métadonnées en lecture seule (`importlib.metadata`, `joblib.load()` en mémoire).

---

## 4. Résultat d'installation de chaque dépendance (`requirements.txt`)

Aucun `pip install` sous Python `3.13` n'a pu être exécuté (`NON TESTABLE`). Le tableau ci-dessous présente les versions exactes de [requirements.txt](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/requirements.txt) (et des dépendances scientifiques transitives observées dans `.venv`) ainsi que leur contrainte déclarée `Requires-Python` :

| Package | Version épinglée / installée | `Requires-Python` (métadonnée) | Installation sous Python 3.13 |
| --- | --- | --- | --- |
| `Django` | `6.1.3` | `>=3.12` | **NON TESTABLE** *(déclaré compatible `>=3.12`)* |
| `djangorestframework` | `3.18.3` | `>=3.10` | **NON TESTABLE** *(déclaré compatible `>=3.10`)* |
| `pyTelegramBotAPI` | `4.37.1` | `>=3.11` | **NON TESTABLE** *(déclaré compatible `>=3.11`)* |
| `python-dotenv` | `1.2.4` | `>=3.10` | **NON TESTABLE** *(déclaré compatible `>=3.10`)* |
| `pandas` | `3.1.2` | `>=3.11` | **NON TESTABLE** *(déclaré compatible `>=3.11`, wheel à vérifier sous Py 3.13)* |
| `scikit-learn` | `1.10.0` | `>=3.12` | **NON TESTABLE** *(déclaré compatible `>=3.12`, wheel à vérifier sous Py 3.13)* |
| `joblib` | `1.6.0` | `>=3.10` | **NON TESTABLE** *(déclaré compatible `>=3.10`)* |
| `paho-mqtt` | `2.2.0` | `>=3.9` | **NON TESTABLE** *(déclaré compatible `>=3.9`)* |
| `numpy` *(dépendance transitive)* | `2.5.5` | `>=3.12` | **NON TESTABLE** *(déclaré compatible `>=3.12`, wheel à vérifier sous Py 3.13)* |
| `scipy` *(dépendance transitive)* | `1.18.1` | `>=3.12` | **NON TESTABLE** *(déclaré compatible `>=3.12`, wheel à vérifier sous Py 3.13)* |

---

## 5. Compatibilité Django

- **Sous Python 3.13 :** **NON TESTABLE** localement (`manage.py check`, `makemigrations --check --dry-run` et le chargement WSGI/apps sous Python `3.13` n'ont pas pu être exécutés sans Python `3.13`).
- **Sous Python 3.14.0 (référence actuelle intacte) :** `Django 6.1.3` exige `>=3.12` (déclarativement compatible `3.13`, mais à prouver par exécution réelle sous `3.13`).

---

## 6. Résultat des tests automatisés

- **Tests sous Python 3.13 :** **NON TESTABLE** (`0` test exécuté sous Python `3.13` suite à l'arrêt demandé).
- **Rappel des derniers tests sous Python 3.14.0 (`TASK 3`, environnement original) :** `75/75` tests réussis (`OK`), non relancés ici puisque l'environnement original n'a pas été modifié.

---

## 7. Compatibilité du modèle IA C1 (`DHT/ml/rf_temp_15m_c1.joblib`)

Inspection en lecture seule des métadonnées de [rf_temp_15m_c1.joblib](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml/rf_temp_15m_c1.joblib) (`1 867 705` octets) sous `.venv` (`Python 3.14.0`) :

- **`sklearn_version` :** `1.10.0`
- **`pandas_version` :** `3.1.2`
- **`numpy_version` :** `2.5.5`
- **`joblib_version` :** `1.6.0`
- **`trained_at` :** `2026-12-25T23:43:53.403562+00:00`
- **Chargement et prédiction sous Python 3.13 :** **NON TESTABLE** sans Python `3.13`. Sur le plan technique, le chargement sous Python `3.13` nécessite idéalement les mêmes versions exactes (`scikit-learn==1.10.0`, `numpy==2.5.5`, `pandas==3.1.2`, `joblib==1.6.0`) ; en cas d'écart sur PythonAnywhere, [DHT/ml_service.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/ml_service.py#L70-L78) renverra proprement `None` et il faudra réentraîner l'artefact via `ml_train_c1.py` directement dans l'environnement cible.

---

## 8. Taille de l'environnement virtuel

- **Environnement Python 3.13 :** non mesurable (`NON TESTABLE`, non créé).
- **Référence mesurée sur `.venv` actuel (`Python 3.14.0`) :** **`363.64 MiB`** sur disque.
  - Cette mesure constitue un point de vigilance majeur pour un hébergement PythonAnywhere gratuit (`512 MiB` de quota total incluant le code, les fichiers statiques collectés, la base SQLite et les logs).

---

## 9. Problèmes détectés

1. **Absence de Python 3.13 sur le poste Windows (`NON CONFORME` au prérequis d'exécution de TASK 6) :** empêche toute validation réelle d'installation de `requirements.txt`, d'exécution de Django `6.1.3` et de chargement de `rf_temp_15m_c1.joblib` sous Python `3.13`.
2. **Python `3.10` inutilisable en repli :** la seconde version installée sur le poste (`Python 3.10`) est inférieure au minimum requis (`>=3.12`) par `Django==6.1.3`, `scikit-learn==1.10.0`, `numpy==2.5.5` et `scipy==1.18.1`.
3. **Empreinte disque élevée des dépendances ML (`363.64 MiB` mesurés dans `.venv`) :** risque de saturation rapide du quota gratuit PythonAnywhere (`512 MiB`) lors de l'installation dans un virtualenv dédié.

---

## 10. Tableau récapitulatif

| Point évalué | Statut | Justification factuelle |
| --- | --- | --- |
| Disponibilité locale de Python 3.13 | **NON CONFORME** | `py -3.13 --version` retourne `No suitable Python runtime found` ; seuls `3.14.0` et `3.10` sont installés. |
| Contraintes déclaratives `Requires-Python` pour `3.13` | **CONFORME** *(déclaratif uniquement)* | Tous les paquets de `requirements.txt` (+ `numpy`/`scipy`) ont `Requires-Python` compatible `3.13` (`<= >=3.12`). |
| Installation `pip install --no-cache-dir -r requirements.txt` sous `3.13` | **NON TESTABLE** | Arrêté faute de runtime Python `3.13`. |
| Compatibilité Django & `manage.py check / makemigrations / test` sous `3.13` | **NON TESTABLE** | Arrêté faute de runtime Python `3.13`. |
| Chargement et prédiction du modèle IA C1 (`.joblib`) sous `3.13` | **NON TESTABLE** | Artefact présent et inspecté sous `3.14` (`sklearn 1.10.0`, `numpy 2.5.5`), non testable sous `3.13` localement. |
| Vérification imports/notifications/MQTT sous `3.13` | **NON TESTABLE** | Arrêté faute de runtime Python `3.13`. |
| Empreinte disque vs quota PythonAnywhere (`512 MiB`) | **PARTIEL** *(point de vigilance)* | `.venv` (`3.14`) occupe déjà `363.64 MiB`, laissant une marge réduite (`~148 MiB`) sur une offre gratuite `512 MiB`. |

---

## 11. Conclusion

**NON VALIDÉ SOUS PYTHON 3.13 À CE STADE (BLOQUÉ PAR L'ABSENCE LOCALE DE PYTHON 3.13) — ENVIRONNEMENT ORIGINAL INTACT.**

Les métadonnées `Requires-Python` de `requirements.txt` ne montrent pas d'incompatibilité théorique avec Python `3.13`, mais **aucune installation ni exécution réelle sous Python 3.13 n'a pu être validée** sur ce poste. Pour lever ce point avant déploiement sur PythonAnywhere, il faudra :
1. soit installer manuellement **Python 3.13** sur le poste Windows puis ré-exécuter l'isolation **TASK 6**,
2. soit tester directement `pip install --no-cache-dir -r requirements.txt`, `manage.py check` et `load_c1_artifact()` dans une console Bash PythonAnywhere en Python `3.13` (en surveillant l'espace disque vis-à-vis des `512 MiB` si offre gratuite).

---

### Confirmation d'intégrité de l'environnement original

- **Aucun fichier du projet original modifié** (seul [AUDIT_COMPATIBILITE_PYTHON_313.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_COMPATIBILITE_PYTHON_313.md) a été créé).
- **Environnement Python `3.14.0` (`.venv`) :** intact et non modifié.
- **Base réelle [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) :** intacte (`SHA256` : `7FD7C6E979DF81306D9A0A57A4C3A8E65873FD1EE695E9349D942D736A0EDFB5`).
- **Tâche Windows `ColdChain_Incident_Escalations` :** toujours `Disabled` ; aucune notification envoyée ; aucun commit/push/déploiement effectué.
