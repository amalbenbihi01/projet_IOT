# Documentation — Cold Chain Monitoring

Index de la documentation technique du projet **Cold Chain Monitoring**.

- **Retour à l'accueil du projet :** [README principal](../README.md)
- **Accès direct — Déploiement PythonAnywhere (HTTPS) :** [AUDIT_PREPARATION_PYTHONANYWHERE.md](./deployment/AUDIT_PREPARATION_PYTHONANYWHERE.md)
- **Accès direct — Conception de la base de données :** [CONCEPTION_BDD.md](./architecture/CONCEPTION_BDD.md)

---

## Structure de `docs/`

### 1. Architecture (`docs/architecture/`)
Modèles de données, contraintes SQLite et administration Django.
- [CONCEPTION_BDD.md](./architecture/CONCEPTION_BDD.md) — Architecture définitive de la base de données.
- [RAPPORT_ADMIN_DJANGO.md](./architecture/RAPPORT_ADMIN_DJANGO.md) — Configuration et règles lecture seule de `/admin/`.

### 2. Déploiement & Sécurité (`docs/deployment/`)
Préparation de la configuration Django, compatibilité Python 3.13 et mise en production sur PythonAnywhere.
- [AUDIT_PREPARATION_PYTHONANYWHERE.md](./deployment/AUDIT_PREPARATION_PYTHONANYWHERE.md) — Guide et audit complet pour PythonAnywhere.
- [AUDIT_TASK7_PYTHONANYWHERE_COMPATIBILITE.md](./deployment/AUDIT_TASK7_PYTHONANYWHERE_COMPATIBILITE.md) — Procédure de validation Python 3.13 sur PythonAnywhere.
- [AUDIT_PREPARATION_SECURISATION_DJANGO.md](./deployment/AUDIT_PREPARATION_SECURISATION_DJANGO.md) — Séparation local / production HTTPS Django.
- [AUDIT_COMPATIBILITE_PYTHON_313.md](./deployment/AUDIT_COMPATIBILITE_PYTHON_313.md) — Constat de compatibilité Python 3.13 en local.

### 3. Audits & Conformité (`docs/audits/`)
Bilans finaux du projet, des tests d'incidents/notifications et de conformité au cahier des charges.
- [AUDIT_FONCTIONNEL_COMPLET_COLD_CHAIN.md](./audits/AUDIT_FONCTIONNEL_COMPLET_COLD_CHAIN.md) — Dernier audit technique et fonctionnel complet.
- [AUDIT_FINAL_GLOBAL_APRES_TESTS.md](./audits/AUDIT_FINAL_GLOBAL_APRES_TESTS.md) — Bilan des 6 phases de test du cycle incidents/notifications.
- [AUDIT_FINAL_CONFORMITE_CAHIER_DES_CHARGES.md](./audits/AUDIT_FINAL_CONFORMITE_CAHIER_DES_CHARGES.md) — Conformité globale aux exigences du projet.

### 4. Intelligence Artificielle C1 (`docs/ia/`)
Documentation du modèle actif `RandomForestRegressor` C1 (prévision à +15 minutes).
- [RESULTATS_IA_C1.md](./ia/RESULTATS_IA_C1.md) — Résultats d'entraînement et métriques du modèle C1.
- [AUDIT_FINAL_IA_C1.md](./ia/AUDIT_FINAL_IA_C1.md) — Audit technique final du modèle C1.

### 5. MQTT & ESP8266 (`docs/mqtt/`)
Contrat du prototype MQTT/Mosquitto et intégration du capteur ESP8266 + DHT11.
- [GUIDE_INTEGRATION_ESP8266_MQTT.md](./mqtt/GUIDE_INTEGRATION_ESP8266_MQTT.md) — Guide d'intégration ESP8266/DHT11 et MQTT.
- [AUDIT_FINAL_CONFORMITE_MQTT.md](./mqtt/AUDIT_FINAL_CONFORMITE_MQTT.md) — Conformité finale du prototype MQTT.

### 6. Archives (`docs/archives/`)
> **Note :** Les documents placés dans [`docs/archives/`](./archives/) sont **historiques** (premiers audits, études préparatoires, plans intermédiaires et anciens rapports IA V1). Ils sont conservés uniquement pour la traçabilité du projet.
