<img src="server/frontend/logo.png" alt="" width="96" />

# Mes Notes

Mes Notes affiche les notes du portail **OASIS de Polytech Sorbonne**, en plus joli et en plus simple.

Il existe en deux versions, qui montrent la même chose :

- 💻 **le site**, qui tourne sur ton ordinateur ;
- 📱 **l'application**, qui tourne sur ton téléphone Android.

> Projet personnel, non officiel : il n'est affilié ni à Polytech Sorbonne ni à l'éditeur d'OASIS.

## C'est quoi, l'idée ?

Imagine qu'OASIS est une grande bibliothèque un peu mal rangée. Mes Notes est un petit robot :

1. Tu lui donnes ta carte de bibliothèque (ton identifiant et ton mot de passe).
2. Il court à la bibliothèque chercher ton cahier de notes.
3. Il revient et te le montre, bien rangé et en couleurs.
4. Quand tu te déconnectes, il oublie tout.

## Ce que tu peux voir

- **Tes notes**, par semestre, par matière ou par UE.
- **Le détail d'une note** en appuyant dessus : coefficient, moyenne de la classe, note la plus basse et la plus haute.
- **Des couleurs** : vert à partir de 14, jaune à partir de 10, rouge en dessous.
- **Tes documents OASIS**, comme tes bulletins, à télécharger.
- **Ton numéro INE et ton adresse mail universitaire.**
- **Ta photo de profil**, qui flotte en petit partout dans le fond une fois connecté.

## 📱 Installer l'application sur ton téléphone

Il faut un téléphone Android 8 ou plus récent, en 64 bits.

1. Sur ton téléphone, ouvre la [branche `apk`](https://github.com/Darkzveller/Oasis_by_me/tree/apk) de ce dépôt.
2. Appuie sur le fichier `MesNotes-….apk`, puis télécharge-le.
3. Ouvre le fichier. Android demande si tu es d'accord, car l'application ne vient pas du Play Store. Accepte.
4. Ouvre « Mes Notes » et connecte-toi.

Tu ne fais ça qu'une fois. Ensuite, l'application te prévient elle-même quand une nouvelle version existe.

## 💻 Lancer le site sur ton ordinateur

Il faut [Python](https://www.python.org/downloads/) 3.10 ou plus récent.

**La première fois**, on récupère le projet et on installe ses outils :

```powershell
git clone https://github.com/Darkzveller/Oasis_by_me.git
cd Oasis_by_me/server
python -m pip install -r requirements.txt flask
```

**Ensuite**, à chaque fois, depuis le dossier `server` :

```powershell
python server.py
```

Ouvre <http://localhost:5000> et connecte-toi. Pour arrêter, appuie sur `Ctrl+C` dans le terminal.

## 🎁 Comment une nouvelle version arrive sur ton téléphone

Imagine que tu fabriques un jouet et que tu veux l'envoyer à un copain. Il faut le numéroter, le fabriquer, fermer la boîte, vérifier ce qu'il y a dedans, puis le poster. Ici, c'est pareil.

### Étape 1 : coller un numéro sur la boîte

Dans `android/app/build.gradle.kts`, on augmente deux numéros :

```kotlin
versionCode = 8        // toujours +1 : c'est lui que le téléphone regarde
versionName = "1.7"    // le nom que toi, tu lis
```

Si on oublie, le téléphone croit qu'il a déjà cette version et ne propose rien.

### Étape 2 : fabriquer le jouet (compiler)

Le code est une recette écrite pour des humains. Le téléphone ne sait pas la lire. **Compiler**, c'est cuisiner la recette pour obtenir un gâteau que le téléphone peut manger.

```powershell
cd android
.\gradlew.bat assembleRelease
```

Le cuisinier s'appelle **Gradle**. Il prend le code Java, le code Python et la page du site, il mélange, et il sort un seul fichier :

```
android/app/build/outputs/apk/release/app-release.apk
```

Un **APK**, c'est la boîte qui contient toute l'application. C'est déjà une sorte de zip, donc pas besoin de la zipper.

### Étape 3 : fermer la boîte avec un cachet (signer)

Autrefois, les rois fermaient leurs lettres avec un cachet de cire que personne d'autre ne possédait. Gradle fait pareil avec une **clé secrète**.

Quand une mise à jour arrive, Android regarde le cachet :

- c'est le même que d'habitude : « d'accord, je l'installe » ;
- il est différent : « je ne te connais pas, je refuse ».

⚠️ Il ne faut donc **jamais perdre cette clé**, et **jamais la mettre sur GitHub**. Gradle utilise la clé de l'ordinateur sur lequel il tourne : pour une vraie mise à jour, il faut compiler avec la clé d'origine.

### Étape 4 : regarder dans la boîte avant de l'envoyer

Ce dépôt est **public** : tout le monde peut lire ce qu'on y met. Avant d'envoyer, on vérifie qu'on n'a pas laissé un mot de passe ou un numéro étudiant.

```powershell
git status
```

Cette commande montre les fichiers qui vont partir. Un fichier que tu ne reconnais pas ? On s'arrête et on regarde.

### Étape 5 : ranger la recette sur GitHub (branche `main`)

GitHub est une armoire sur Internet, et une **branche** est une étagère de cette armoire. L'étagère `main` garde la recette, c'est-à-dire le code.

```powershell
git add .
git commit -m "Ce que j'ai changé"
git push
```

- `git add .` : je mets mes fichiers dans un carton.
- `git commit` : je ferme le carton et j'écris dessus ce qu'il contient.
- `git push` : je pose le carton sur l'étagère.

`git_push.bat` fait les trois d'un coup. Pense à changer le message à l'intérieur.

### Étape 6 : poser le jouet sur l'autre étagère (branche `apk`)

L'étagère `apk` ne garde que l'application toute prête. Depuis le dossier `android` :

```powershell
python publier.py
```

Ce petit script y pose deux choses :

- **la boîte** : l'application, nommée `MesNotes-8.apk` ;
- **une étiquette** : `version.json`, avec le numéro de version et l'**empreinte** de la boîte. L'empreinte est comme une empreinte digitale : si un seul petit bout du fichier change, elle change aussi.

<details>
<summary>Pour les curieux : les commandes que lance le script</summary>

| Commande | En mots simples |
| --- | --- |
| `git hash-object -w` | Je donne un fichier à garder à Git (une fois pour l'APK, une fois pour l'étiquette) |
| `git mktree` | Je mets les deux fichiers dans un dossier |
| `git commit-tree` | Je ferme le carton et j'écris la version dessus |
| `git push --force origin <commit>:refs/heads/apk` | J'enlève l'ancien carton de l'étagère `apk` et je pose le nouveau |

Le `--force` veut dire « remplace ». On garde seulement la dernière version, sinon l'armoire serait vite pleine : chaque APK pèse environ 23 Mo. L'étagère `main` n'est pas touchée.

</details>

### Étape 7 : le téléphone fait le reste

Quand tu ouvres l'application :

1. Elle lit l'étiquette sur GitHub : « la dernière version est la 8 ».
2. Elle regarde son propre numéro : « moi, je suis la 7 ».
3. 8 est plus grand que 7, donc elle te propose la mise à jour.
4. Tu dis oui, elle télécharge la boîte et vérifie l'empreinte.
5. Android vérifie le cachet et te demande de confirmer. C'est fini !

### En résumé

| Étape | Image | Commande |
| --- | --- | --- |
| 1. Numéroter | Coller un numéro sur la boîte | modifier `build.gradle.kts` |
| 2. Compiler | Cuisiner la recette | `.\gradlew.bat assembleRelease` |
| 3. Signer | Mettre le cachet de cire | fait par Gradle |
| 4. Contrôler | Regarder dans la boîte | `git status` |
| 5. Envoyer le code | Étagère `main` | `git add`, `git commit`, `git push` |
| 6. Publier l'application | Étagère `apk` | `python publier.py` |
| 7. Mettre à jour | Le téléphone lit l'étiquette | rien à taper |

Pour compiler, l'ordinateur a besoin de Python 3.12, d'un JDK 17 (Java) et du SDK Android 36.

## 🗂️ Ce qu'il y a dans les dossiers

| Endroit | À quoi ça sert |
| --- | --- |
| `server/server.py` | Le chef du site : il reçoit les demandes et répond |
| `server/backend/auth.py` | Ouvre et ferme la porte d'OASIS |
| `server/backend/scraper.py` | Va chercher les pages et la photo |
| `server/backend/parser.py` | Lit la page et en sort les notes |
| `server/backend/documents.py` | S'occupe des documents, du numéro INE et du mail |
| `server/backend/config.py` | Le carnet d'adresses d'OASIS |
| `server/frontend/` | Ce que tu vois : la page et le logo |
| `android/` | L'application, qui réutilise `backend` et `frontend` |
| `android/publier.py` | Pose l'application sur l'étagère `apk` |

Le site et l'application partagent le même code : quand on change la page, les deux changent.

## 🔒 Et mes secrets ?

- Ton mot de passe sert seulement à te connecter à OASIS. Mes Notes ne l'enregistre pas.
- Tes notes, ta photo, ton INE et ton mail ne sont pas enregistrés non plus : ils disparaissent quand tu te déconnectes.
- Seuls les documents que **tu** télécharges restent sur ton appareil.
- La connexion à OASIS reste ouverte pour pouvoir télécharger tes documents. Elle se ferme quand tu te déconnectes. Sur le site, elle ne sert plus après 20 minutes sans téléchargement.
- Il ne faut jamais mettre sur GitHub un mot de passe, une page OASIS enregistrée ou un fichier `.har`. Le fichier `.gitignore` est la liste des choses que Git n'a pas le droit d'emporter.

## Ce qui peut coincer

- Si OASIS change ses pages, le robot peut ne plus retrouver les notes. Il faudra lui réapprendre à lire.
- Le numéro du semestre est compté à partir de ta première année sur OASIS. Il peut être différent du numéro officiel.
- Le site est fait pour ton ordinateur. Il ne faut pas le mettre en ligne tel quel.
