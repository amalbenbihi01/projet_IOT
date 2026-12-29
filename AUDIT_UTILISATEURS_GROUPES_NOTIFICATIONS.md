# AUDIT_UTILISATEURS_GROUPES_NOTIFICATIONS — Audit préalable utilisateurs, groupes et notifications

Audit technique en lecture seule de l'état de l'authentification, des groupes Django et du système d'escalade des notifications (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`).

> **Périmètre et restrictions respectés :** audit strictement en lecture seule ; aucun fichier existant modifié, aucun utilisateur ni groupe créé, aucune donnée de [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3) modifiée, aucun email/message Telegram envoyé, aucune valeur secrète exposée et aucun commit/push effectué.

---

## 1. État actuel des utilisateurs, groupes et authentification

### 1.1 Base de données réelle ([db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3))

| Entité / table | État vérifié | Détail |
| --- | --- | --- |
| Utilisateurs (`auth_user`) | **`0` utilisateur** (`0` actif, `0` superutilisateur) | Aucun opérateur ni administrateur créé actuellement. |
| Groupes (`auth_group`) | **`0` groupe** (`[]`) | Les groupes `TECHNICIAN`, `MANAGER` et `CEO` n'existent pas encore en base. |
| Associations (`auth_user_groups`) | **`0` association** | Aucun utilisateur rattaché à un groupe. |
| Gestion via Django Admin (`/admin/`) | **Disponible** | `User` et `Group` sont enregistrés par défaut dans `admin.site._registry` via `django.contrib.auth`. |

### 1.2 Composants d'authentification et permissions dans le code
- **Modèles ([DHT/models.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/models.py)) :**
  - `RoleChoices` (`TECHNICIAN`, `MANAGER`, `CEO`) correspond aux trois groupes attendus.
  - `Incident.closed_by`, `Incident.archived_by`, `Acknowledgment.user`, `Comment.user` et `Notification.recipient_user` référencent `settings.AUTH_USER_MODEL` (`auth.User`, `on_delete=models.PROTECT`).
- **Endpoints ([DHT/api.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/api.py#L406-L565), [DHT/urls.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/urls.py)) :**
  - `POST /api/auth/login/` (`LoginAPIView`) : authentification par session Django + retour `{authenticated, username, role}`.
  - `POST /api/auth/logout/` (`LogoutAPIView`) : fermeture de session.
  - `GET /api/auth/me/` (`CurrentUserAPIView`) : consultation de la session courante.
  - `_resolve_user_role(user)` : inspecte `user.groups` selon l'ordre `(CEO, MANAGER, TECHNICIAN)` avec repli sur `TECHNICIAN` si aucun groupe n'est associé.
- **Égalité fonctionnelle des trois rôles (cahier des charges) :**
  - Confirmé dans `IncidentAckAPIView`, `IncidentCommentAPIView` et `IncidentArchiveAPIView` : tous exigent uniquement `SessionAuthentication` + `IsAuthenticated` + protection CSRF (`@ensure_csrf_cookie` sur `dashboard_view`).
  - Aucune restriction de permission ne différencie `TECHNICIAN`, `MANAGER` et `CEO` dans l'application : **les trois rôles disposent des mêmes capacités fonctionnelles** et seule la priorité temporelle des notifications les distingue.

---

## 2. Audit des notifications et de l'escalade

### 2.1 Règles implémentées dans [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py)
- **`ensure_role_groups()` :** crée de façon idempotente `TECHNICIAN`, `MANAGER` et `CEO` via `Group.objects.get_or_create(name=role)` *(appelée par la commande `check_incident_escalations`, ainsi qu'à la volée dans `get_email_recipients(role)`)*.
- **Délais d'escalade (`ESCALATION_RULES`) :**
  - Niveau `1` — `TECHNICIAN` : `0 s` (immédiat à l'ouverture de l'incident) ;
  - Niveau `2` — `MANAGER` : `3600 s` (`1 heure` après `opened_at`) ;
  - Niveau `3` — `CEO` : `7200 s` (`2 heures` après `opened_at`).
- **Comportement après ACK :** `process_incident_escalations()` ne contrôle que `incident.status == Incident.Status.OPEN`, sans jamais tester `is_acknowledged` → l'escalade continue normalement après un ACK.
- **Notifications de résolution :** `send_resolution_notifications(incident)` envoie `[Retour à la normale]` (`notification_type=RESOLUTION`, `escalation_level=0`) à chaque couple unique `(channel, recipient_address)` ayant reçu avec succès (`SENT`) une alerte pendant l'incident.
- **Traçabilité, idempotence et gestion des échecs :** `_deliver_notification()` crée une tentative `PENDING`, exécute l'envoi Gmail (`send_mail`) ou Telegram (`telebot.TeleBot.send_message`) sous bloc `try/except`, masque les secrets via `_sanitize_error()`, met à jour en `FAILED` (sans annuler la mesure en base) ou `SENT` avec `completed_at`, et bloque les doublons via les contraintes `unique_pending_notification_per_event` et `unique_sent_notification_per_event`.

### 2.2 État de la configuration Email & Telegram ([projet/settings.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/projet/settings.py), [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example) et `.env`)

- **Routage Email (`get_email_recipients(role)`) :** sélectionne d'abord les `User.email` valides des membres actifs (`is_active=True`) du groupe du rôle ; sinon utilise la variable de secours `.env` correspondante.
- **Routage Telegram (`get_telegram_recipients(role)`) :** lit directement la variable `.env` du rôle (aucun modèle `UserProfile` conformément aux décisions `TASK 02.2`).

| Variable attendue | Déclarée dans `.env.example` | Chargée dans `settings.py` | État dans `.env` réel *(sans valeur)* |
| --- | --- | --- | --- |
| `EMAIL_HOST_USER` | Oui | Oui (`MAILERS` + `DEFAULT_FROM_EMAIL`) | **CONFIGURÉE** |
| `EMAIL_HOST_PASSWORD` | Oui | Oui (`MAILERS`) | **CONFIGURÉE** |
| `EMAIL_TECHNICIAN` | Oui | Oui | **MANQUANTE / VIDE** |
| `EMAIL_MANAGER` | Oui | Oui | **MANQUANTE / VIDE** |
| `EMAIL_CEO` | Oui | Oui | **MANQUANTE / VIDE** |
| `TELEGRAM_TOKEN` | Oui | Oui | **CONFIGURÉE** |
| `TELEGRAM_CHAT_ID` | Oui | Oui *(héritée TP1, non utilisée par escalade)* | **CONFIGURÉE** |
| `TELEGRAM_TECHNICIAN_CHAT_ID` | Oui | Oui | **MANQUANTE / VIDE** |
| `TELEGRAM_MANAGER_CHAT_ID` | Oui | Oui | **MANQUANTE / VIDE** |
| `TELEGRAM_CEO_CHAT_ID` | Oui | Oui | **MANQUANTE / VIDE** |
| `DJANGO_SECRET_KEY` | Oui | Oui *(avec valeur dev de secours)* | **MANQUANTE / VIDE** |

### 2.3 Tâche planifiée d'escalade
- **Commande existante :** [DHT/management/commands/check_incident_escalations.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/management/commands/check_incident_escalations.py) appelle `ensure_role_groups()` puis `process_incident_escalations(incident)` sur chaque incident `OPEN`.
- **État sur le poste (vérification `Get-ScheduledTask`) :** **aucune tâche planifiée** (ni Task Scheduler Windows ni cron) n'est actuellement configurée pour exécuter périodiquement `manage.py check_incident_escalations`.

---

## 3. Risques et blocages identifiés

1. **Silence total des alertes dans l'état actuel :** avec `0` utilisateur en base et les `6` variables de rôle (`EMAIL_*` et `TELEGRAM_*_CHAT_ID`) vides dans `.env`, `get_email_recipients()` et `get_telegram_recipients()` retournent `[]` pour les `3` niveaux ; aucun mail ni message Telegram ne serait envoyé lors d'un incident réel. *(Note : `TELEGRAM_CHAT_ID` présent dans `.env` n'est pas utilisé en fallback par `get_telegram_recipients`.)*
2. **Connexion dashboard et `/admin/` impossibles :** sans utilisateur actif ni superutilisateur en `db.sqlite3`, personne ne peut se connecter à `/admin/` ni effectuer d'ACK/commentaire/archivage sur le dashboard.
3. **Escalade Manager (`+1 h`) et CEO (`+2 h`) bloquée si capteur silencieux :** sans tâche planifiée exécutant `check_incident_escalations`, les paliers supérieurs ne s'exécutent qu'à l'arrivée d'une nouvelle mesure `POST /post/`.
4. **Absence d'adresses email ou chat ID distincts en TP :** si un même `chat_id` Telegram est temporairement renseigné dans plusieurs variables de rôle en `.env` pour tester, la contrainte `unique_sent_notification_per_event` inclut `escalation_level` — ce qui autorise un niveau différent, mais en production réelle il faudra idéalement un destinataire distinct par rôle.

---

## 4. Plan précis de mise en œuvre proposé pour TASK 08.2 (après validation)

1. **Création des 3 groupes Django (`TECHNICIAN`, `MANAGER`, `CEO`) :**
   - Exécuter `ensure_role_groups()` (ou une commande d'initialisation dédiée sans toucher aux mesures historiques) afin de créer exactement `TECHNICIAN`, `MANAGER` et `CEO` dans `db.sqlite3`, avec permissions fonctionnelles strictement identiques pour les opérateurs.
2. **Création des comptes utilisateurs et du superutilisateur :**
   - Guider ou assister la création du superutilisateur (`manage.py createsuperuser`, saisie manuelle du mot de passe) et créer les utilisateurs actifs associés aux groupes `TECHNICIAN`, `MANAGER`, `CEO` (avec adresses `email` valides pour le routage Gmail, et mots de passe saisis/définis de façon sécurisée hors dépôt Git).
3. **Configuration des variables d'environnement manquantes dans `.env` :**
   - Compléter manuellement dans `.env` (hors Git) : `EMAIL_TECHNICIAN`, `EMAIL_MANAGER`, `EMAIL_CEO` et `TELEGRAM_TECHNICIAN_CHAT_ID`, `TELEGRAM_MANAGER_CHAT_ID`, `TELEGRAM_CEO_CHAT_ID` (sans jamais exposer les secrets).
4. **Mise en place de la tâche planifiée pour `check_incident_escalations` :**
   - Configurer (ou fournir/installer avec ton accord) une tâche planifiée Windows exécutant périodiquement `.\.venv\Scripts\python.exe manage.py check_incident_escalations` dans `C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp` (ex. toutes les 5 minutes) et documenter la commande équivalente pour PythonAnywhere.
5. **Vérifications :**
   - Contrôler en base le nombre d'utilisateurs actifs, la présence des `3` groupes et leurs rattachements, vérifier la résolution `get_email_recipients` / `get_telegram_recipients`, exécuter `manage.py check`, `manage.py test`, et vérifier que les rôles ont exactement les mêmes droits applicatifs sur `/api/incidents/`.

**En attente de ta validation avant toute exécution ou modification.**
