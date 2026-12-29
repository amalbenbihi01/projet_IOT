# CONCEPTION_BDD — Architecture définitive de la base de données Cold Chain Monitoring

Document de conception finalisé pour le projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`), basé sur [AUDIT_PROJET.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/AUDIT_PROJET.md) et vérifié pour **Django 6.1.3** et **SQLite 3.50.4**.

> **Statut :** Phase de conception et de documentation uniquement. Aucun fichier Python, aucune migration et aucune donnée de `db.sqlite3` n'ont été modifiés.

---

## 1. Diagramme relationnel actualisé

```mermaid
erDiagram
    AUTH_GROUP ||--o{ AUTH_USER_GROUPS : "attribue_role"
    AUTH_USER ||--o{ AUTH_USER_GROUPS : "appartient_a"

    AUTH_USER ||--o{ ACKNOWLEDGMENT : "acquitte"
    AUTH_USER ||--o{ COMMENT : "redige"
    AUTH_USER ||--o{ NOTIFICATION : "cible"
    AUTH_USER ||--o{ INCIDENT : "cloture_ou_archive"

    REFRIGERATOR ||--o{ SENSOR : "possede"
    REFRIGERATOR ||--o{ MEASUREMENT : "recoit_mesures"
    REFRIGERATOR ||--o{ INCIDENT : "genere"

    SENSOR ||--o{ MEASUREMENT : "produit"

    INCIDENT ||--o{ ACKNOWLEDGMENT : "historise_ack"
    INCIDENT ||--o{ COMMENT : "contient"
    INCIDENT ||--o{ NOTIFICATION : "journalise"

    REFRIGERATOR {
        int id PK
        string code UK
        string name
        string location
        float min_temp
        float max_temp
        bool is_active
        datetime created_at
    }

    SENSOR {
        int id PK
        int refrigerator_id FK
        string device_uid UK
        string sensor_type
        bool is_active
        datetime last_seen_at
        datetime created_at
    }

    MEASUREMENT {
        int id PK
        int refrigerator_id FK
        int sensor_id FK
        float temperature
        float humidity
        datetime recorded_at
    }

    INCIDENT {
        int id PK
        int refrigerator_id FK
        string status
        string severity
        int escalation_level
        bool is_acknowledged
        datetime opened_at
        datetime closed_at
        int closed_by_id FK
        datetime archived_at
        int archived_by_id FK
        int duration_seconds
        float trigger_temp
        float min_temp_observed
        float max_temp_observed
        int out_of_range_count
    }

    ACKNOWLEDGMENT {
        int id PK
        int incident_id FK
        int user_id FK
        string role_at_ack
        string note
        datetime acknowledged_at
    }

    COMMENT {
        int id PK
        int incident_id FK
        int user_id FK
        text content
        datetime created_at
    }

    NOTIFICATION {
        int id PK
        int incident_id FK
        int recipient_user_id FK
        string notification_type
        int escalation_level
        string recipient_role
        string channel
        string recipient_address
        text message
        string delivery_status
        text error_detail
        datetime sent_at
    }

    AUTH_USER {
        int id PK
        string username UK
        string email
        bool is_active
    }

    AUTH_GROUP {
        int id PK
        string name UK
    }
```

---

## 2. Modèles et champs définitifs

### 2.1 `Refrigerator`
Représente chaque enceinte réfrigérée et porte ses seuils thermiques configurables.

| Champ | Type Django | Contraintes / Défaut | Description |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | `primary_key=True` | Clé primaire |
| `code` | `CharField(max_length=50)` | `unique=True` | Code métier (ex. `FRIGO-01`) |
| `name` | `CharField(max_length=100)` | obligatoire | Nom du réfrigérateur |
| `location` | `CharField(max_length=150)` | `blank=True, default=""` | Emplacement physique |
| `min_temp` | `FloatField` | `default=2.0` | Seuil minimal autorisé (°C) |
| `max_temp` | `FloatField` | `default=8.0` | Seuil maximal autorisé (°C) |
| `is_active` | `BooleanField` | `default=True` | Surveillance active ou non |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Date de création |

### 2.2 `Sensor`
Représente un capteur DHT11 / ESP8266 installé dans un réfrigérateur.

| Champ | Type Django | Contraintes / Défaut | Description |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | `primary_key=True` | Clé primaire |
| `refrigerator` | `ForeignKey(Refrigerator)` | `on_delete=PROTECT, related_name="sensors"` | Réfrigérateur équipé (protégé contre la suppression) |
| `device_uid` | `CharField(max_length=64)` | `unique=True` | Identifiant matériel (ex. `esp8266-001`) |
| `sensor_type` | `CharField(max_length=30)` | `default="DHT11"` | Modèle de capteur |
| `is_active` | `BooleanField` | `default=True` | État du capteur |
| `last_seen_at` | `DateTimeField` | `null=True, blank=True` | Dernière trame reçue |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Date d'enregistrement |

### 2.3 `Measurement` (remplacement progressif de `Dht11`)
Stocke l'historique complet des mesures de température et d'humidité.

| Champ | Type Django | Contraintes / Défaut | Description |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | `primary_key=True` | Clé primaire (conserve les IDs existants de `Dht11`) |
| `refrigerator` | `ForeignKey(Refrigerator)` | `on_delete=PROTECT, related_name="measurements"` | Réfrigérateur mesuré |
| `sensor` | `ForeignKey(Sensor)` | `on_delete=PROTECT, null=True, blank=True, related_name="measurements"` | Capteur source |
| `temperature` | `FloatField` | obligatoire | Température (°C) |
| `humidity` | `FloatField` | obligatoire | Humidité relative (%) |
| `recorded_at` | `DateTimeField` | `auto_now_add=True, db_index=True` | Horodatage d'enregistrement (ex-champ `date`) |

### 2.4 `Incident`
Trace le cycle de vie complet d'une anomalie thermique (`temperature < min_temp` ou `temperature > max_temp`).

| Champ | Type Django | Contraintes / Défaut | Description |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | `primary_key=True` | Clé primaire |
| `refrigerator` | `ForeignKey(Refrigerator)` | `on_delete=PROTECT, related_name="incidents"` | Réfrigérateur concerné |
| `status` | `CharField(max_length=20)` | `choices=['OPEN', 'CLOSED', 'ARCHIVED'], default='OPEN', db_index=True` | État de l'incident |
| `severity` | `CharField(max_length=20)` | `choices=['LOW_TEMP', 'HIGH_TEMP'], default='HIGH_TEMP'` | Type de dépassement (`< min_temp` ou `> max_temp`) |
| `escalation_level` | `PositiveSmallIntegerField` | `default=0` | Plus haut palier déjà déclenché (`0`: aucun, `1`: Technicien, `2`: Manager, `3`: CEO) |
| `is_acknowledged` | `BooleanField` | `default=False` | Indique si au moins un ACK a été enregistré |
| `opened_at` | `DateTimeField` | `auto_now_add=True` | Date/heure d'ouverture |
| `closed_at` | `DateTimeField` | `null=True, blank=True` | Date/heure de fermeture (`None` tant que `OPEN`) |
| `closed_by` | `ForeignKey(User)` | `on_delete=PROTECT, null=True, blank=True, related_name="closed_incidents"` | Utilisateur ayant clôturé (ou `None` si clôture auto) |
| `archived_at` | `DateTimeField` | `null=True, blank=True` | Date/heure d'archivage |
| `archived_by` | `ForeignKey(User)` | `on_delete=PROTECT, null=True, blank=True, related_name="archived_incidents"` | Utilisateur ayant archivé |
| `duration_seconds` | `PositiveIntegerField` | `null=True, blank=True` | Durée figée à la fermeture (`None` tant que `OPEN`) |
| `trigger_temp` | `FloatField` | obligatoire | Température ayant déclenché l'incident |
| `min_temp_observed` | `FloatField` | obligatoire | Température minimale observée durant l'incident |
| `max_temp_observed` | `FloatField` | obligatoire | Température maximale observée durant l'incident |
| `out_of_range_count` | `PositiveIntegerField` | `default=1` | Nombre de mesures hors plage enregistrées |

### 2.5 `Acknowledgment`
Journal immuable (append-only) de chaque prise en charge d'un incident.

| Champ | Type Django | Contraintes / Défaut | Description |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | `primary_key=True` | Clé primaire |
| `incident` | `ForeignKey(Incident)` | `on_delete=PROTECT, related_name="acknowledgments"` | Incident pris en charge |
| `user` | `ForeignKey(User)` | `on_delete=PROTECT, related_name="incident_acknowledgments"` | Opérateur ayant effectué l'ACK |
| `role_at_ack` | `CharField(max_length=20)` | `choices=['TECHNICIAN', 'MANAGER', 'CEO'], default='TECHNICIAN'` | Rôle de l'utilisateur au moment de l'ACK |
| `note` | `CharField(max_length=255)` | `blank=True, default=""` | Note facultative de prise en charge |
| `acknowledged_at` | `DateTimeField` | `auto_now_add=True` | Date et heure de l'action |

### 2.6 `Comment`
Conserve l'historique des commentaires opérateurs liés à un incident.

| Champ | Type Django | Contraintes / Défaut | Description |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | `primary_key=True` | Clé primaire |
| `incident` | `ForeignKey(Incident)` | `on_delete=PROTECT, related_name="comments"` | Incident commenté |
| `user` | `ForeignKey(User)` | `on_delete=PROTECT, related_name="incident_comments"` | Auteur du commentaire |
| `content` | `TextField` | obligatoire | Texte du commentaire |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Date/heure de création |

### 2.7 `Notification`
Journal immuable (append-only) de chaque tentative d'envoi d'alerte, réussie ou échouée.

| Champ | Type Django | Contraintes / Défaut | Description |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | `primary_key=True` | Clé primaire |
| `incident` | `ForeignKey(Incident)` | `on_delete=PROTECT, related_name="notifications"` | Incident associé |
| `recipient_user` | `ForeignKey(User)` | `on_delete=PROTECT, null=True, blank=True, related_name="notifications"` | Compte utilisateur destinataire (si associé) |
| `notification_type` | `CharField(max_length=20)` | `choices=['ALERT', 'RESOLUTION'], default='ALERT'` | Type de notification (`ALERT` d'escalade ou `RESOLUTION` de clôture) |
| `escalation_level` | `PositiveSmallIntegerField` | `default=1` | Palier (`1`: Technicien, `2`: Manager, `3`: CEO) |
| `recipient_role` | `CharField(max_length=20)` | `choices=['TECHNICIAN', 'MANAGER', 'CEO']` | Rôle ciblé |
| `channel` | `CharField(max_length=20)` | `choices=['EMAIL', 'TELEGRAM', 'MOBILE_PUSH', 'VOICE_CALL']` | Canal d'envoi (`EMAIL` et `TELEGRAM` actifs ; `MOBILE_PUSH` et `VOICE_CALL` prévus pour extension future) |
| `recipient_address` | `CharField(max_length=150)` | obligatoire | Email, `chat_id` ou identifiant cible |
| `message` | `TextField` | obligatoire | Contenu exact du message envoyé |
| `delivery_status` | `CharField(max_length=20)` | `choices=['SENT', 'FAILED'], default='SENT'` | Résultat de la tentative |
| `error_detail` | `TextField` | `blank=True, default=""` | Message d'erreur technique si `FAILED` |
| `sent_at` | `DateTimeField` | `auto_now_add=True` | Date et heure de la tentative |

---

## 3. Relations, protection historique et contraintes

### 3.1 Protection contre la suppression des données historiques

Toutes les relations vers les données métier (`Refrigerator`, `Sensor`, `Measurement`, `Incident`, `Acknowledgment`, `Comment`, `Notification`, `User`) utilisent **`on_delete=models.PROTECT`** :
- Aucun réfrigérateur ayant des mesures ou incidents ne peut être supprimé par erreur.
- Aucun incident ayant des ACK, commentaires ou notifications ne peut être effacé (on utilise uniquement `status='ARCHIVED'`).
- Aucun utilisateur ayant effectué un ACK, un commentaire ou clôturé un incident ne peut être supprimé physiquement (utiliser `user.is_active = False` à la place).

### 3.2 Contraintes d'intégrité (Django 6.1.3 + SQLite 3.50.4)

1. **Seuils thermiques valides (`Refrigerator`) :**
   ```python
   models.CheckConstraint(
       condition=models.Q(min_temp__lt=models.F("max_temp")),
       name="check_refrigerator_min_lt_max",
   )
   ```
2. **Un seul incident `OPEN` par réfrigérateur (`Incident`) :**
   ```python
   models.UniqueConstraint(
       fields=["refrigerator"],
       condition=models.Q(status="OPEN"),
       name="unique_open_incident_per_refrigerator",
   )
   ```
3. **Cohérence stricte des dates et de la durée (`Incident`) :**
   - Un incident `OPEN` ne doit avoir ni `closed_at`, ni `duration_seconds`, ni `archived_at`.
   - Un incident `CLOSED` doit avoir `closed_at >= opened_at` et `duration_seconds IS NOT NULL`.
   - Un incident `ARCHIVED` doit avoir `closed_at >= opened_at`, `duration_seconds IS NOT NULL` et `archived_at >= closed_at`.
   ```python
   models.CheckConstraint(
       condition=(
           models.Q(
               status="OPEN",
               closed_at__isnull=True,
               duration_seconds__isnull=True,
               archived_at__isnull=True,
           )
           | models.Q(
               status="CLOSED",
               closed_at__isnull=False,
               closed_at__gte=models.F("opened_at"),
               duration_seconds__isnull=False,
               archived_at__isnull=True,
           )
           | models.Q(
               status="ARCHIVED",
               closed_at__isnull=False,
               closed_at__gte=models.F("opened_at"),
               duration_seconds__isnull=False,
               archived_at__isnull=False,
               archived_at__gte=models.F("closed_at"),
           )
       ),
       name="check_incident_lifecycle_consistency",
   )
   ```
4. **Index recommandés :**
   - `Measurement` : index sur `(refrigerator, -recorded_at)` pour les graphiques ECharts et les séries Random Forest.
   - `Incident` : index sur `(refrigerator, status)` et `(-opened_at)`.
   - `Notification` : index sur `(incident, escalation_level, sent_at)`.

---

## 4. Stratégie de migration de `Dht11` vers `Measurement`

La table actuelle `DHT_dht11` dans `db.sqlite3` contient **2 mesures existantes** (`id=1` et `id=2`). La migration s'effectuera en **3 étapes automatisées sans aucune perte de données** :

1. **Migration 1 (schéma de référence + évolution réversible) :**
   - Création des modèles `Refrigerator` et `Sensor`.
   - `RenameModel(old_name="Dht11", new_name="Measurement")` (renomme la table `DHT_dht11` → `DHT_measurement` tout en conservant toutes les lignes et leurs `id`).
   - `RenameField(model_name="measurement", old_name="date", new_name="recorded_at")`.
   - Ajout sur `Measurement` des champs `refrigerator` et `sensor` avec `null=True, blank=True`.
2. **Migration 2 (`migrations.RunPython` — migration de données) :**
   - Création d'un enregistrement par défaut :
     - `Refrigerator(code="FRIGO-01", name="Réfrigérateur Principal", min_temp=2.0, max_temp=8.0)`
     - `Sensor(refrigerator=frigo, device_uid="esp8266-001", sensor_type="DHT11")`
   - Rattachement de toutes les lignes existantes (`Measurement.objects.filter(refrigerator__isnull=True).update(refrigerator=frigo, sensor=sensor)`).
3. **Migration 3 (durcissement + modèles incidents) :**
   - Passage de `Measurement.refrigerator` à `null=False` (`AlterField`) une fois les anciennes lignes rattachées.
   - Création des modèles `Incident`, `Acknowledgment`, `Comment` et `Notification`.

> **Sécurité préalable :** Avant d'exécuter `migrate` lors de l'implémentation, une copie de sauvegarde locale de `db.sqlite3` sera réalisée.

---

## 5. Compatibilité avec les anciennes API (`/list/` et `/post/`)

Pour que les clients existants (tests actuels, requêtes HTTP simples, ESP8266 minimal) continuent de fonctionner sans rupture pendant et après l'évolution vers `Measurement` :

| Endpoint existant | Comportement maintenu | Adaptation interne prévue |
| --- | --- | --- |
| **`GET /list/`** (`Dlist`) | Retourne toujours HTTP `200 OK` avec `{"data": [{"id", "temperature", "humidity", "date"}, ...]}` contenant **toutes les mesures** (anciennes + nouvelles). | `DHT11serialize` pointera sur `Measurement` en exposant le champ `date` via `serializers.DateTimeField(source="recorded_at", read_only=True)` et les champs optionnels `refrigerator` / `sensor` si besoin sans casser la clé `"date"`. |
| **`POST /post/`** (`Dhtviews`) | Continue d'accepter un JSON minimal `{"temperature": 24.5, "humidity": 54.0}` et retourne HTTP `201 Created` avec `{"id", "temperature", "humidity", "date"}`. | Si `device_uid` ou `refrigerator` n'est pas fourni dans le payload, le serializer/vue rattache automatiquement la mesure au capteur par défaut (`esp8266-001` / `FRIGO-01`). Si `device_uid` est fourni, le capteur correspondant est utilisé. |
| **Compatibilité Python (`Dht11`)** | Les anciens imports `from .models import Dht11` restent compatibles pendant la transition. | Alias explicite `Dht11 = Measurement` dans `DHT/models.py` (ou mise à jour groupée de `DHT/api.py`, `DHT/serializers.py`, `DHT/admin.py`, `DHT/tests.py` lors de TASK 03). |

---

## 6. Gestion des ACK et des notifications

### 6.1 Règles des ACK (`Acknowledgment`)
- Un incident peut recevoir **plusieurs ACK successifs** (par exemple un Technicien qui prend en charge, puis un Manager qui confirme ou ajoute une note).
- Chaque ACK insère une **nouvelle ligne** dans `Acknowledgment` avec `incident`, `user`, `role_at_ack`, `note` et `acknowledged_at`.
- **Aucune suppression ni modification** des ACK précédents n'est autorisée.
- Lors du premier ACK, `Incident.is_acknowledged` passe à `True`.
- **Signification métier :** l'ACK signifie uniquement que l'alerte a été prise en connaissance par un opérateur ; il ne signifie pas que le problème est résolu. **Un ACK n'arrête jamais l'escalade et ne ferme jamais l'incident.**

### 6.2 Règles des notifications, escalade et idempotence (`Notification`)

1. **Paliers et délais d'escalade (calculés depuis `opened_at`, tant que `status == "OPEN"`, même si `is_acknowledged == True`) :**
   - **Niveau 1 — `TECHNICIAN`** : notification **immédiate** à l'ouverture de l'incident (`t >= opened_at`).
   - **Niveau 2 — `MANAGER`** : notification après **1 heure** (`t - opened_at >= 3600 s`) si l'incident est toujours `OPEN`.
   - **Niveau 3 — `CEO`** : notification après **2 heures** (`t - opened_at >= 7200 s`) si l'incident est toujours `OPEN`.

2. **Double mécanisme de déclenchement de l'escalade :**
   - **À chaque réception de mesure** (`POST /post/` / ingestion capteur) : vérification immédiate des paliers atteints pour l'incident ouvert.
   - **Commande Django planifiable** *(implémentée dans une tâche ultérieure, ex. exécutée périodiquement via cron / tâche planifiée)* : parcourt tous les incidents dont `status == "OPEN"`, calcule le temps écoulé depuis `opened_at`, et déclenche les paliers `2` (`+1 h`) ou `3` (`+2 h`) même si l'ESP8266 cesse d'envoyer des mesures.

3. **Règle d'idempotence (un seul déclenchement par palier et par incident) :**
   - Avant d'envoyer les notifications d'un palier `L` (`1`, `2` ou `3`), le service verrouille logiquement le palier via une mise à jour conditionnelle atomique :
     `Incident.objects.filter(pk=incident.pk, status="OPEN", escalation_level__lt=L).update(escalation_level=L)`
     complétée par une vérification `not Notification.objects.filter(incident=incident, notification_type="ALERT", escalation_level=L).exists()`.
   - Un seul appel (ingestion de mesure ou commande planifiée) obtient `updated == 1` : chaque palier ne peut donc jamais être déclenché deux fois pour un même incident.

4. **Résolution des destinataires Email (priorité stricte) :**
   - **Priorité 1 :** récupérer les adresses `User.email` valides et non vides des utilisateurs **actifs** (`is_active=True`) appartenant au groupe Django du palier (`TECHNICIAN`, `MANAGER` ou `CEO`).
   - **Priorité 2 (secours) :** si aucun destinataire valide n'est trouvé dans le groupe, utiliser l'adresse de secours configurée dans `.env` :
     - `EMAIL_TECHNICIAN`
     - `EMAIL_MANAGER`
     - `EMAIL_CEO`
   - *(Aucune adresse réelle ni mot de passe n'est stocké dans Git ; seules des clés vides figurent dans `.env.example`.)*

5. **Destinataires Telegram (V1) :** configurés via `.env` (sans modèle `UserProfile` pour le moment) :
   - `TELEGRAM_TECHNICIAN_CHAT_ID`
   - `TELEGRAM_MANAGER_CHAT_ID`
   - `TELEGRAM_CEO_CHAT_ID`

6. **Traçabilité et extensibilité :**
   - Chaque tentative d'envoi (Email ou Telegram, alerte ou résolution) crée une **nouvelle ligne** dans `Notification` :
     - Succès → `delivery_status="SENT"`, `error_detail=""`.
     - Échec (réseau, quota SMTP, token invalide…) → `delivery_status="FAILED"`, `error_detail="<type/message d'erreur>"` (sans bloquer l'API `POST /post/`).
   - Les anciennes notifications ne sont **jamais écrasées** lors d'une relance ou d'une escalade.
   - **Extensibilité future :** `channel` inclut les choix `MOBILE_PUSH` (notifications mobiles) et `VOICE_CALL` (appels téléphoniques) dès la conception du schéma ; le service d'envoi ne traite aujourd'hui que `EMAIL` et `TELEGRAM` *(les canaux mobiles et appels ne sont pas implémentés à ce stade)*.

---

## 7. Gestion des rôles Django

La gestion des rôles repose sur les groupes natifs **`django.contrib.auth.models.Group`** :

- **3 groupes créés par migration de données (ou commande d'initialisation) :**
  - `TECHNICIAN` (niveau d'alerte `1` — immédiat)
  - `MANAGER` (niveau d'alerte `2` — +1 h)
  - `CEO` (niveau d'alerte `3` — +2 h)
- **Capacités fonctionnelles :** les trois groupes reçoivent les mêmes permissions fonctionnelles sur le dashboard et les incidents (consultation des mesures, ACK, ajout de commentaires, clôture/archivage).
- **Différence métier :** uniquement la **priorité et le délai de notification** lors de l'escalade d'un incident qui reste `OPEN` (y compris s'il a déjà été acquitté).
- **Configuration des contacts V1 :** aucun modèle `UserProfile` n'est créé pour le moment ; les emails utilisent en priorité `User.email` des membres actifs de chaque groupe avec repli sur `EMAIL_TECHNICIAN`, `EMAIL_MANAGER`, `EMAIL_CEO` dans `.env`, et les `chat_id` Telegram proviennent de `TELEGRAM_TECHNICIAN_CHAT_ID`, `TELEGRAM_MANAGER_CHAT_ID`, `TELEGRAM_CEO_CHAT_ID`.
- **Traçabilité complète :** chaque action stocke l'utilisateur acteur (`Acknowledgment.user` + `role_at_ack`, `Comment.user`, `Incident.closed_by`, `Incident.archived_by`).

---

## 8. Règles de calcul de la durée, clôture automatique et notification de résolution

1. **À l'ouverture (`status = "OPEN"`) :**
   - `opened_at` est fixé automatiquement (`auto_now_add=True`).
   - `closed_at = None`, `duration_seconds = None`, `archived_at = None`.
2. **Pendant l'incident (`status == "OPEN"`) :**
   - La durée affichée sur le dashboard est calculée dynamiquement côté Python/API (sans écrire en base à chaque seconde) :
     `current_duration_seconds = int((timezone.now() - incident.opened_at).total_seconds())`.
   - Tant que les mesures restent hors plage, l'incident reste `OPEN` et l'escalade progresse (Technicien immédiat → Manager à `+1 h` → CEO à `+2 h`), même si un ACK a été posé.
3. **Clôture automatique (`OPEN` → `CLOSED`) et notification « Retour à la normale » :**
   - Lorsqu'une nouvelle mesure confirme le retour de la température dans la plage configurée du réfrigérateur (`min_temp <= temperature <= max_temp`), l'incident ouvert est **automatiquement clôturé** via une transition atomique (`Incident.objects.filter(pk=incident.pk, status="OPEN").update(...)`), qui fixe simultanément :
     - `status = "CLOSED"`
     - `closed_at = timezone.now()`
     - `duration_seconds = max(0, int((closed_at - opened_at).total_seconds()))`
     - `closed_by = None` *(clôture automatique par mesure conforme)*
   - **Notification de résolution (conditionnelle à une clôture effective) :**
     - Uniquement si la transition `OPEN → CLOSED` a réellement eu lieu (`updated == 1`), le service envoie une notification **« Retour à la normale »** via **Email** et **Telegram** aux destinataires ayant déjà reçu les alertes de cet incident (extraits des lignes `Notification` existantes de l'incident avec `notification_type="ALERT"`, dédoublonnés par `(channel, recipient_address)`).
     - Chaque tentative d'envoi de résolution est enregistrée dans `Notification` avec `notification_type="RESOLUTION"` et son statut `SENT` ou `FAILED`.
     - Si aucun incident n'était ouvert ou si la clôture n'a pas eu lieu, **aucune notification de résolution n'est envoyée**.
   - Tous les `Acknowledgment`, `Comment` et `Notification` restent intégralement conservés.
   - Dès que `status` passe à `CLOSED`, la contrainte partielle `status="OPEN"` autorise l'ouverture d'un nouvel incident en cas de future anomalie.
4. **À l'archivage (`CLOSED` → `ARCHIVED`) :**
   - `opened_at`, `closed_at` et `duration_seconds` restent inchangés ; seuls `status = "ARCHIVED"`, `archived_at = timezone.now()` et `archived_by = user` sont renseignés.
5. **Cohérence garantie :** la `CheckConstraint` en base interdit tout `closed_at` ou `duration_seconds` sur un incident `OPEN`, et interdit tout incident `CLOSED`/`ARCHIVED` sans `closed_at >= opened_at` ni `duration_seconds`.

---

## 9. Contraintes métier récapitulées

- **Un seul incident `OPEN` par réfrigérateur :** garanti par `UniqueConstraint(fields=["refrigerator"], condition=Q(status="OPEN"))` + `transaction.atomic()`.
- **Un incident acquitté reste `OPEN` et continue son escalade :** l'ACK met `is_acknowledged=True` sans changer `status` ni stopper les notifications Manager (`+1 h`) et CEO (`+2 h`).
- **Clôture automatique au retour à la normale :** dès qu'une mesure respecte `min_temp <= temperature <= max_temp`, l'incident passe à `CLOSED` avec `closed_at` et `duration_seconds` figés.
- **Pas de doublon d'incident :** tant qu'un incident `OPEN` existe pour le réfrigérateur, toute nouvelle mesure hors plage met à jour cet incident (`min_temp_observed`, `max_temp_observed`, `out_of_range_count`, escalade) sans en créer un second.
- **Seuils configurables par réfrigérateur :** `min_temp=2.0`, `max_temp=8.0` modifiables par équipement.
- **Conservation intégrale des données :** aucune suppression des mesures `Dht11` pendant la migration, et protection `on_delete=PROTECT` sur toutes les relations historiques.

---

## 10. Ordre recommandé de création des modèles

1. **`Refrigerator`** *(entité racine, sans dépendance)*
2. **`Sensor`** *(FK `PROTECT` vers `Refrigerator`)*
3. **`Measurement`** *(évolution de `Dht11` via `RenameModel` + `RunPython` pour préserver les 2 mesures existantes)*
4. **`Incident`** *(FK `PROTECT` vers `Refrigerator` + contrainte unique conditionnelle sur `status="OPEN"` + contrainte de cycle de vie)*
5. **`Acknowledgment`** *(FK `PROTECT` vers `Incident` et `auth.User`, append-only)*
6. **`Comment`** *(FK `PROTECT` vers `Incident` et `auth.User`, append-only)*
7. **`Notification`** *(FK `PROTECT` vers `Incident` et `auth.User`, append-only)*
