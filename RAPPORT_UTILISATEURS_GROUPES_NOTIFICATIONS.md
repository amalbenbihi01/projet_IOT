# RAPPORT_UTILISATEURS_GROUPES_NOTIFICATIONS — Configuration utilisateurs, groupes et notifications

Compte rendu de la mise en œuvre de `TASK 08.2` pour le projet **Cold Chain Monitoring** (`C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp`).

> **Contraintes respectées :** aucun compte utilisateur ni superutilisateur créé automatiquement, aucun mot de passe généré, aucune modification de `.env`, aucune notification réelle envoyée, aucune modification des modèles, migrations, dashboard ou données historiques (`db.sqlite3`), et aucun commit/push.

---

## 1. Travaux effectués et fichiers modifiés

### 1.1 Groupes Django créés dans [db.sqlite3](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/db.sqlite3)
- Exécution idempotente (vérifiée sur `2` appels successifs) de `ensure_role_groups()` depuis [DHT/notifications.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/notifications.py) :
  - `id=1` : `TECHNICIAN` (`0` permission différenciée)
  - `id=2` : `MANAGER` (`0` permission différenciée)
  - `id=3` : `CEO` (`0` permission différenciée)
- `auth_user` inchangé (`0` utilisateur, aucun superutilisateur créé automatiquement) et `DHT_measurement` inchangé (`2` mesures historiques).

### 1.2 Vérification de [`.env.example`](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/.env.example)
- Les `6` variables attendues sont déjà toutes présentes dans `.env.example` (aucune modification nécessaire, aucune valeur existante écrasée) :
  - `EMAIL_TECHNICIAN=`
  - `EMAIL_MANAGER=`
  - `EMAIL_CEO=`
  - `TELEGRAM_TECHNICIAN_CHAT_ID=`
  - `TELEGRAM_MANAGER_CHAT_ID=`
  - `TELEGRAM_CEO_CHAT_ID=`

### 1.3 Fichier modifié : [DHT/tests.py](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/DHT/tests.py#L1795-L1972)
- Ajout de la classe `UsersAndGroupsParityTests` (`4` nouveaux tests), complétant les tests existants de `ColdChainNotificationTests` et `OperatorActionsAndAuthTests` (`100 %` mockés, zéro envoi réel).

### 1.4 Livrable créé
- [RAPPORT_UTILISATEURS_GROUPES_NOTIFICATIONS.md](file:///c:/Users/pc/OneDrive/Desktop/Projet_Labo_Temp/RAPPORT_UTILISATEURS_GROUPES_NOTIFICATIONS.md).

---

## 2. Vérifications et tests réalisés

1. **`.\.venv\Scripts\python.exe -m py_compile DHT\tests.py` :** **OK** (`0`).
2. **`.\.venv\Scripts\python.exe manage.py check` :** `System check identified no issues (0 silenced).`
3. **`.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run` :** `No changes detected`
4. **`.\.venv\Scripts\python.exe manage.py test` :** **`Ran 60 tests in 62.950s — OK`** (`60/60` réussis, `0` échec, `0` ignoré), couvrant :
   - Création idempotente des `3` groupes `TECHNICIAN`, `MANAGER` et `CEO` sans permissions métier différentes (`permissions_count = 0`), sans suppression d'autres groupes ;
   - Création d'utilisateur et affectation aux groupes depuis Django Admin (`/admin/auth/user/add/`, `/admin/auth/user/<id>/change/`), puis résolution de rôle à la connexion ;
   - Égalité complète des capacités fonctionnelles pour `TECHNICIAN`, `MANAGER` et `CEO` (consultation `/api/dashboard/`, ACK, commentaire et archivage d'incident) ;
   - Routage Email (membres actifs du groupe prioritaires puis repli `.env`) et Telegram par rôle ;
   - Conservation exacte des délais (`ESCALATION_RULES` : `0 s` Technicien, `3600 s` Manager, `7200 s` CEO), continuité après ACK, notifications de résolution et gestion isolée des erreurs (`PENDING` → `FAILED` avec masquage des secrets).

---

## 3. Planification Windows prête à créer (non activée sans validation)

Conformément à la règle « ne pas lancer une tâche qui provoquerait des envois réels sans validation préalable », la tâche Windows n'a pas été activée automatiquement. Voici les commandes PowerShell prêtes à exécuter une fois `.env` complété :

### Création de la tâche planifiée (fréquence : toutes les 1 minute)
```powershell
$action = New-ScheduledTaskAction `
    -Execute "C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp\.venv\Scripts\python.exe" `
    -Argument "manage.py check_incident_escalations" `
    -WorkingDirectory "C:\Users\pc\OneDrive\Desktop\Projet_Labo_Temp"

$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask `
    -TaskName "ColdChain_CheckIncidentEscalations" `
    -Action $action `
    -Trigger $trigger `
    -Description "Vérifie chaque minute les paliers d'escalade des incidents Cold Chain OPEN."
```

### Commandes de vérification et gestion
```powershell
# Vérifier l'état et la dernière exécution
Get-ScheduledTask -TaskName "ColdChain_CheckIncidentEscalations" | Get-ScheduledTaskInfo

# Tester manuellement une exécution (après renseignement de .env)
.\.venv\Scripts\python.exe manage.py check_incident_escalations

# Désactiver / réactiver / supprimer si nécessaire
Disable-ScheduledTask -TaskName "ColdChain_CheckIncidentEscalations"
Enable-ScheduledTask -TaskName "ColdChain_CheckIncidentEscalations"
Unregister-ScheduledTask -TaskName "ColdChain_CheckIncidentEscalations" -Confirm:$false
```

---

## 4. Interventions manuelles qui restent à ta charge

1. **Créer le superutilisateur local :**
   ```powershell
   .\.venv\Scripts\python.exe manage.py createsuperuser
   ```
2. **Créer les comptes opérateurs dans Django Admin (`/admin/auth/user/`) :**
   - Renseigner un username, mot de passe, **adresse email valide** (`is_active = True`) et associer chaque compte au groupe `TECHNICIAN`, `MANAGER` ou `CEO`.
3. **Compléter manuellement `.env` (hors Git) avec les destinataires réels :**
   - `EMAIL_TECHNICIAN=` *(adresse email de secours Technicien)*
   - `EMAIL_MANAGER=` *(adresse email de secours Manager)*
   - `EMAIL_CEO=` *(adresse email de secours CEO)*
   - `TELEGRAM_TECHNICIAN_CHAT_ID=` *(chat ID Telegram Technicien)*
   - `TELEGRAM_MANAGER_CHAT_ID=` *(chat ID Telegram Manager)*
   - `TELEGRAM_CEO_CHAT_ID=` *(chat ID Telegram CEO)*
4. **Activer la tâche planifiée Windows** avec les commandes de la section `3` une fois les destinataires `.env` et utilisateurs configurés et validés pour l'envoi réel.
