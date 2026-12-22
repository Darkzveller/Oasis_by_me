"""
Publie l'APK compilé : les applications installées proposeront la mise à jour.

    .\\gradlew.bat assembleRelease
    python publier.py

L'APK va sur la branche "apk" du dépôt, qui ne garde que la dernière version.
Avant de compiler, augmenter versionCode et versionName dans app/build.gradle.kts.
Toujours signer avec la même clé, sinon Android refuse la mise à jour.
"""

import hashlib
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "app/build/outputs/apk/release"


def git(*args, stdin: bytes | None = None) -> str:
    result = subprocess.run(["git", *args], cwd=HERE, input=stdin,
                            stdout=subprocess.PIPE, check=True)
    return result.stdout.decode().strip()


def main():
    element = json.loads((OUTPUT / "output-metadata.json").read_text("utf-8"))["elements"][0]
    apk = OUTPUT / element["outputFile"]
    code, name = element["versionCode"], element["versionName"]
    version = json.dumps({
        "versionCode": code,
        "versionName": name,
        "sha256": hashlib.sha256(apk.read_bytes()).hexdigest(),
    }, indent=2).encode()

    # Le commit est créé sans toucher aux fichiers ni à la branche en cours
    files = {
        f"MesNotes-{code}.apk": git("hash-object", "-w", "--no-filters", str(apk)),
        "version.json": git("hash-object", "-w", "--stdin", stdin=version),
    }
    tree = git("mktree", stdin="".join(
        f"100644 blob {sha}\t{path}\n" for path, sha in files.items()).encode())
    commit = git("commit-tree", tree, "-m", f"Mes Notes {name}")
    git("push", "--force", "origin", f"{commit}:refs/heads/apk")
    print(f"Version {name} publiée.")


if __name__ == "__main__":
    main()
