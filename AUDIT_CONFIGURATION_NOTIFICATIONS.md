# AUDIT_CONFIGURATION_NOTIFICATIONS — Audit de configuration des notifications Gmail et Telegram

Audit technique strictement en lecture seule évaluant la configuration actuelle des notifications **Gmail (SMTP)** et **Telegram** dans le projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`).

> **Contraintes strictes respectées :** aucun mot de passe, token, identifiant Telegram ou secret affiché ; aucun fichier existant modifié ; aucun email ni message Telegram réel envoyé ; [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) inchangée ; aucune tâche planifiée Windows créée ; aucun commit ni push Git.

---

## 1. Synthèse de l'audit

- **Canaux techniques SMTP Gmail & Telegram :** configurés dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L129-L150) et alimentés par `.env` (`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `TELEGRAM_TOKEN` présents et non vides).
- **Groupes & Utilisateurs (Email opérationnel) :** les `3` groupes `TECHNICIAN`, `MANAGER` et `CEO` existent avec exactement les mêmes `52` permissions Django (aucune permission métier différenciée), et `3` utilisateurs actifs dotés d'une adresse email valide y sont rattachés (`1` par rôle) en plus d'un superutilisateur actif. **Le routage Email des `3` rôles résout donc déjà `1` destinataire chacun via les groupes Django.**
- **Telegram par rôle (non opérationnel actuellement) :** bien que `TELEGRAM_TOKEN` et l'ancienne variable `TELEGRAM_CHAT_ID` soient renseignés dans `.env`, les `3` variables attendues par [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L24-L28) (`TELEGRAM_TECHNICIAN_CHAT_ID`, `TELEGRAM_MANAGER_CHAT_ID`, `TELEGRAM_CEO_CHAT_ID`) sont **absentes/vides dans `.env`**. Aucune notification Telegram ne partira donc tant qu'elles ne seront pas renseignées.
- **Planification Windows :** le service Windows `Schedule` (Planificateur de tâches) est actif (`Running`, `Automatic`), permettant de planifier `check_incident_escalations`, mais **aucune tâche planifiée n'est encore enregistrée**.

---

## 2. Vérifications détaillées

### 2.1 Paramètres SMTP Gmail (`projet/settings.py`)

Vérifié dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L129-L143) et contrôlé en lecture seule via `django.core.mail.get_connection()` :

| Paramètre | Valeur / Source | État vérifié |
| --- | --- | --- |
| `MAILERS['default']['BACKEND']` | `'django.core.mail.backends.smtp.EmailBackend'` | Conforme Django `6.1.3` |
| `MAILERS['default']['OPTIONS']['host']` | `'smtp.gmail.com'` | Vérifié (`smtp.gmail.com`) |
| `MAILERS['default']['OPTIONS']['port']` | `587` | Vérifié (`587`) |
| `MAILERS['default']['OPTIONS']['use_tls']` | `True` | Vérifié (`True`) |
| `MAILERS['default']['OPTIONS']['username']` | `os.environ.get('EMAIL_HOST_USER', '')` | Renseigné et non vide dans `.env` *(valeur masquée)* |
| `MAILERS['default']['OPTIONS']['password']` | `os.environ.get('EMAIL_HOST_PASSWORD', '')` | Renseigné et non vide dans `.env` *(valeur masquée)* |
| `DEFAULT_FROM_EMAIL` | `os.environ.get('EMAIL_HOST_USER', '')` | Renseigné et non vide *(valeur masquée)* |

### 2.2 Paramètres Telegram (`projet/settings.py`)

Vérifié dans [projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py#L145-L150) :

| Paramètre | Rôle dans le code | État dans `.env` |
| --- | --- | --- |
| `TELEGRAM_TOKEN` | Jeton du bot utilisé par `telebot.TeleBot(token)` dans [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L186-L190) | **Renseigné** *(valeur masquée)* |
| `TELEGRAM_CHAT_ID` | Ancienne variable historique (non lue par `DHT/notifications.py`) | **Renseigné** *(non utilisée pour le routage par rôle)* |
| `TELEGRAM_TECHNICIAN_CHAT_ID` | Destinataire Telegram niveau `1` (`TECHNICIAN`) | **Manquant / non renseigné** |
| `TELEGRAM_MANAGER_CHAT_ID` | Destinataire Telegram niveau `2` (`MANAGER`) | **Manquant / non renseigné** |
| `TELEGRAM_CEO_CHAT_ID` | Destinataire Telegram niveau `3` (`CEO`) | **Manquant / non renseigné** |

### 2.3 Variables de destinataires par rôle dans `.env` et [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example)

Les `6` clés attendues sont toutes déclarées à vide dans [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example#L4-L11), mais **aucune des `6` n'est présente ni renseignée dans `.env`** :

| Variable `.env` | Présente dans `.env` | Non vide | Impact actuel |
| --- | --- | --- | --- |
| `EMAIL_TECHNICIAN` | Non | Non | Compensé par l'utilisateur actif du groupe `TECHNICIAN` ; aucun repli `.env` si le groupe perd son membre |
| `EMAIL_MANAGER` | Non | Non | Compensé par l'utilisateur actif du groupe `MANAGER` ; aucun repli `.env` si le groupe perd son membre |
| `EMAIL_CEO` | Non | Non | Compensé par l'utilisateur actif du groupe `CEO` ; aucun repli `.env` si le groupe perd son membre |
| `TELEGRAM_TECHNICIAN_CHAT_ID` | Non | Non | **Bloquant Telegram N1** (`0` destinataire résolu) |
| `TELEGRAM_MANAGER_CHAT_ID` | Non | Non | **Bloquant Telegram N2** (`0` destinataire résolu) |
| `TELEGRAM_CEO_CHAT_ID` | Non | Non | **Bloquant Telegram N3** (`0` destinataire résolu) |

### 2.4 Groupes Django (`TECHNICIAN`, `MANAGER`, `CEO`)

Contrôle direct dans [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) :

- **Groupes présents (`4` au total) :**
  - `TECHNICIAN` (`id=1`) : `52` permissions, `1` utilisateur membre.
  - `MANAGER` (`id=2`) : `52` permissions, `1` utilisateur membre.
  - `CEO` (`id=3`) : `52` permissions, `1` utilisateur membre.
  - `dev` (`id=4`) : `52` permissions, `0` utilisateur membre *(groupe additionnel hors escalade Cold Chain)*.
- **Vérification d'égalité :** l'ensemble des `52` permissions est strictement identique entre `TECHNICIAN`, `MANAGER` et `CEO` (`EQUAL_PERMS = True`), respectant l'absence de droits différenciés entre les trois rôles.

### 2.5 Utilisateurs associés à chaque groupe

Contrôle direct dans `auth_user` / `auth_user_groups` ([db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3)) :

| Compte (`id`) | Statut | Groupes | Email valide renseigné | Rôle dans le routage |
| --- | --- | --- | --- | --- |
| `id=1` | Actif (`is_staff=True`, `is_superuser=True`) | Aucun | *(hors groupe)* | Administration Django (`/admin/`) |
| `id=4` | Actif (`is_staff=False`, `is_superuser=False`) | `TECHNICIAN` | **Oui** | Destinataire Email niveau `1` (`get_email_recipients('TECHNICIAN')` → `1`) |
| `id=3` | Actif (`is_staff=False`, `is_superuser=False`) | `MANAGER` | **Oui** | Destinataire Email niveau `2` (`get_email_recipients('MANAGER')` → `1`) |
| `id=2` | Actif (`is_staff=False`, `is_superuser=False`) | `CEO` | **Oui** | Destinataire Email niveau `3` (`get_email_recipients('CEO')` → `1`) |

- **Résolution effective constatée en lecture seule :**
  - `get_email_recipients(role)` : `TECHNICIAN = 1`, `MANAGER = 1`, `CEO = 1`.
  - `get_telegram_recipients(role)` : `TECHNICIAN = 0`, `MANAGER = 0`, `CEO = 0`.

### 2.6 Fonctionnement de [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py)

1. **Paliers et délais (`ESCALATION_RULES`, [L17-L21](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L17-L21)) :**
   - Niveau `1` : `TECHNICIAN` à `0 s` (immédiat à l'ouverture de l'incident) ;
   - Niveau `2` : `MANAGER` à `3600 s` (`1 heure` après `opened_at`) ;
   - Niveau `3` : `CEO` à `7200 s` (`2 heures` après `opened_at`).
2. **Résolution des destinataires :**
   - **Email (`get_email_recipients()`, [L53-L73](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L53-L73)) :** sélectionne en priorité les utilisateurs actifs (`is_active=True`) du groupe correspondant possédant un email valide (dédupliqués), puis utilise `EMAIL_<ROLE>` uniquement si aucun utilisateur actif du groupe n'a d'email valide.
   - **Telegram (`get_telegram_recipients()`, [L76-L82](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L76-L82)) :** lit exclusivement `TELEGRAM_<ROLE>_CHAT_ID` dans `settings` ; aucun repli vers `TELEGRAM_CHAT_ID` ni champ utilisateur dédié.
3. **Continuité après ACK :** `process_incident_escalations()` ([L247-L303](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L247-L303)) ne filtre que sur `incident.status == Incident.Status.OPEN` ; un incident acquitté (`is_acknowledged=True`) reste `OPEN` et poursuit son escalade vers `MANAGER` puis `CEO`.
4. **Notifications de résolution :** `send_resolution_notifications()` ([L306-L352](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L306-L352)) vérifie `incident.status == Incident.Status.CLOSED` et notifie uniquement les couples `(channel, recipient_address)` ayant reçu au moins une alerte avec `delivery_status='SENT'`.
5. **Idempotence, erreurs et sécurité :**
   - Trace chaque envoi dans `Notification` (`PENDING` → `SENT` ou `FAILED`), bloque les doublons `SENT` et récupère les `PENDING` expirés après `300 s` (`DEFAULT_PENDING_TIMEOUT_SECONDS`).
   - Intercepte toute exception d'envoi SMTP/Telegram pour ne jamais faire échouer l'enregistrement de la mesure, et masque `TELEGRAM_TOKEN` ainsi que le mot de passe SMTP via `_sanitize_error()` ([L94-L110](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py#L94-L110)) avant journalisation/BDD.

### 2.7 Commande [check_incident_escalations.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/check_incident_escalations.py)

- Appelle `ensure_role_groups()` de façon idempotente au démarrage.
- Parcourt tous les incidents `OPEN` triés par `id` (`Incident.objects.select_related("refrigerator").filter(status=Incident.Status.OPEN).order_by("id")`).
- Isole chaque incident dans un `try/except` : l'erreur sur un incident incrémente `errors` et journalise l'incident sans interrompre les autres incidents `OPEN`.
- Affiche en fin d'exécution : `Incidents vérifiés=..., notifications envoyées=..., erreurs=...`.

### 2.8 Possibilité de planification sous Windows

- **Service Planificateur de tâches Windows (`Schedule`) :** vérifié actif (`Status = Running`, `StartType = Automatic`).
- **Tâche existante :** aucune tâche planifiée `ColdChain*` ou `escalation*` n'est actuellement enregistrée (`Get-ScheduledTask` ne retourne rien).
- **Faisabilité technique :** la commande peut être planifiée immédiatement sans interaction via `Register-ScheduledTask` en pointant vers `C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp\.venv\Scripts\python.exe` avec l'argument `manage.py check_incident_escalations` et le répertoire de travail `C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp` (ex. toutes les `1 minute`), comme documenté dans [RAPPORT_UTILISATEURS_GROUPES_NOTIFICATIONS.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/RAPPORT_UTILISATEURS_GROUPES_NOTIFICATIONS.md#L56-L86).
- **Point d'attention Windows :** si l'utilisateur souhaite une exécution en arrière-plan même sans session ouverte ou avec un poste verrouillé, la configuration du principal de tâche planifiée devra être adaptée lors de la création ; et en environnement de test local, la tâche ne doit être activée qu'une fois les destinataires validés pour éviter tout envoi réel non souhaité.

---

## 3. Configurations manquantes et écarts identifiés

1. **Variables Telegram par rôle manquantes dans `.env` *(prioritaire pour Telegram)* :**
   - `TELEGRAM_TECHNICIAN_CHAT_ID`
   - `TELEGRAM_MANAGER_CHAT_ID`
   - `TELEGRAM_CEO_CHAT_ID`
   *(Sans ces `3` variables, aucune alerte Telegram ne partira, même si `TELEGRAM_TOKEN` et `TELEGRAM_CHAT_ID` sont présents dans `.env`.)*
2. **Variables Email de repli manquantes dans `.env` *(recommandé en sécurité de repli)* :**
   - `EMAIL_TECHNICIAN`
   - `EMAIL_MANAGER`
   - `EMAIL_CEO`
   *(Les emails partent déjà grâce aux `3` membres actifs des groupes, mais ces variables restent recommandées si un groupe se retrouve temporairement sans utilisateur actif ou sans email.)*
3. **Tâche planifiée Windows non créée :**
   - Sans planification périodique de `python manage.py check_incident_escalations` (toutes les `1 minute`), l'escalade `+1 h` (Manager) et `+2 h` (CEO) ne se déclenchera que lors de l'arrivée d'une nouvelle mesure et non à l'heure exacte si le capteur cesse d'émettre.
4. **Tests réels sans mock :**
   - Aucun essai réel contrôlé (Gmail SMTP + Telegram Bot API sur incident d'essai isolé ou validé) n'a encore confirmé la réception effective des alertes multi-rôles et de leur résolution.

---

## Conclusion

La configuration **Email Gmail** est **opérationnelle en code et résout déjà 1 destinataire actif par rôle** grâce aux `3` comptes créés dans les groupes `TECHNICIAN`, `MANAGER` et `CEO`. En revanche, le canal **Telegram par rôle est bloqué** tant que `TELEGRAM_TECHNICIAN_CHAT_ID`, `TELEGRAM_MANAGER_CHAT_ID` et `TELEGRAM_CEO_CHAT_ID` ne sont pas ajoutés à `.env`, les `3` emails de repli `EMAIL_*` ne sont pas encore dans `.env`, et la **tâche planifiée Windows** pour `check_incident_escalations` reste à créer et valider.
