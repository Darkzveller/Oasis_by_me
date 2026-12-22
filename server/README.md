# OASIS — Mes Notes

Une interface web simple et moderne pour consulter ses notes du portail **OASIS de Polytech Sorbonne**.

On se connecte avec ses identifiants OASIS habituels : l'application récupère la page « Mes notes » du portail et l'affiche sous une forme plus lisible, sur ordinateur comme sur petit écran.

> Projet personnel, non officiel : il n'est affilié ni à Polytech Sorbonne ni à l'éditeur d'OASIS.

## Fonctionnalités

- **Notes par semestre**, avec la moyenne du semestre quand OASIS la fournit.
- **Deux vues** : par matière, ou regroupées par UE avec les ECTS.
- **Détail d'une note** en cliquant dessus : coefficient, moyenne de la classe, note minimale, note maximale et position dans la classe.
- **Épreuves** de chaque matière, avec leur date et leur note.
- **Code couleur** : vert à partir de 14, jaune à partir de 10, rouge en dessous.
- **Fond bleu animé**, avec un interrupteur à glisser qui fait flotter la photo de profil OASIS en petits exemplaires.

## Installation

Il faut [Python](https://www.python.org/downloads/) 3.10 ou plus récent et un compte OASIS Polytech Sorbonne.

```powershell
git clone https://github.com/Darkzveller/Oasis_by_me.git
cd Oasis_by_me/server
python -m pip install -r requirements.txt flask
```

Flask est ajouté à la commande car il ne figure pas encore dans `requirements.txt`.

## Utilisation

```powershell
python server.py
```

Ouvrir ensuite <http://localhost:5000> et se connecter avec ses identifiants OASIS. `Ctrl+C` dans le terminal arrête le serveur.

Cette version n'est accessible que depuis l'ordinateur qui lance le serveur. Sur un téléphone, utiliser l'application Android.

## Application Android

Le dossier `android/` contient l'application pour téléphone (Android 8 ou plus récent, 64 bits). Elle embarque le code de `backend/` et la page de `frontend/`, et se connecte directement à OASIS, sans serveur.

Pour la compiler, il faut Python 3.12, un JDK 17 et le SDK Android 36. Depuis `android/` :

```powershell
.\gradlew.bat assembleRelease
```

L'APK est créé dans `android/app/build/outputs/apk/release/`. `python publier.py` le publie ensuite sur la branche `apk` de ce dépôt : à l'ouverture, l'application propose la nouvelle version et Android demande de confirmer l'installation.

## Fonctionnement

1. La page web envoie les identifiants au serveur Flask local (`POST /api/login`).
2. Le serveur se connecte au portail OASIS et télécharge la page des notes.
3. Il en extrait les semestres, UE, matières et épreuves, puis récupère la photo de profil si elle existe.
4. Il lit le numéro INE, l'adresse mail universitaire et la liste des documents disponibles (bulletins, formulaires), et renvoie le tout en JSON à la page, qui l'affiche.
5. Il garde la session OASIS ouverte, en mémoire, pour télécharger les documents demandés. Il la ferme à la déconnexion. Après 20 minutes sans téléchargement, elle n'est plus utilisable.

| Fichier | Rôle |
| --- | --- |
| `server.py` | Serveur Flask : sert la page et l'API |
| `backend/auth.py` | Connexion et déconnexion OASIS |
| `backend/scraper.py` | Téléchargement des pages et de la photo |
| `backend/documents.py` | Numéro INE, mail, liste et téléchargement des documents |
| `backend/parser.py` | Extraction des notes depuis le HTML |
| `backend/config.py` | Adresses et paramètres du portail |
| `frontend/index.html` | Interface complète (HTML, CSS et JavaScript) |

## Confidentialité

- `server.py` n'enregistre ni les identifiants, ni les notes, ni la photo, ni le numéro INE, ni l'adresse mail, ni les documents sur le disque. Le mot de passe sert uniquement à se connecter à OASIS.
- Seule la préférence du fond photo est conservée, dans le navigateur.
- Ne pas publier d'identifiants, de pages OASIS enregistrées ni de captures réseau `.har`. Le fichier `.gitignore` écarte celles du projet.

## Limites connues

- L'application lit le HTML d'OASIS : un changement du portail peut casser la récupération des notes.
- Les semestres sont numérotés à partir de la plus ancienne année renvoyée par OASIS, qui devient S1/S2. Le numéro affiché peut donc différer du numéro officiel.
- Le serveur tourne en mode développement et n'est pas prévu pour être mis en ligne tel quel.
