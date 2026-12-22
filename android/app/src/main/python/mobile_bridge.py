"""
Équivalent des routes /api/... de server.py, sans Flask.

Appelé par MainActivity.java, toujours depuis le même fil d'exécution : reçoit
et renvoie du JSON sous forme de texte, avec les mêmes champs que la version web.
"""

import json
import re

from backend import auth, documents, scraper
from backend.parser import parse_marks

# Session OASIS gardée en mémoire pour télécharger les documents
_session = None


def login(body: str) -> str:
    logout()  # reconnexion sans être passé par "Se déconnecter"
    return _json(_login(json.loads(body)))


def logout() -> str:
    global _session
    session, _session = _session, None
    if session is not None:
        _logout(session)
    return _json({"ok": True})


def download(document_id: str) -> tuple:
    """Renvoie (réponse JSON, nom, type, contenu), ou (erreur JSON, None, None, None)."""
    if _session is None:
        return _download_error("Session expirée. Reconnectez-vous.")
    try:
        doc = documents.download_document(_session, document_id)
    except documents.DocumentError as e:
        return _download_error(str(e))
    except Exception as e:
        print(f"Téléchargement impossible : {type(e).__name__}")
        return _download_error("Impossible de joindre OASIS.")
    # Le nom vient d'OASIS : aucun séparateur de dossier ni caractère de contrôle
    name = re.sub(r'[\x00-\x1f/\\:*?"<>|]+', "_", doc.filename).strip(" .") or "document"
    return _json({"ok": True}), name, doc.mimetype, doc.content


def _download_error(message: str) -> tuple:
    return _json(_error(message)), None, None, None


def _json(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False)


def _login(body: dict) -> dict:
    global _session
    identifiant = body.get("login", "").strip()
    mot_de_passe = body.get("password", "").strip()
    if not identifiant or not mot_de_passe:
        return _error("Identifiant ou mot de passe manquant.")

    try:
        session = auth.login(identifiant, mot_de_passe)
    except auth.LoginError as e:
        return _error(str(e))
    except Exception as e:
        # Le détail technique va dans les journaux, pas à l'écran du téléphone
        print(f"Connexion impossible : {type(e).__name__}")
        return _error("Impossible de joindre OASIS. Vérifiez votre connexion Internet.")

    try:
        data = parse_marks(scraper.fetch_marks_html(session))
    except Exception as e:
        _logout(session)
        return _error(f"Erreur lors de la récupération des notes : {e}")

    photo = _photo(session)
    docs, profile = _documents_page(session)
    if docs:
        _session = session
    else:
        _logout(session)
    return {"ok": True, "data": data, "photo": photo, "documents": docs, "profile": profile}


def _photo(session) -> str | None:
    # La photo ne sert qu'à la décoration : son absence ne bloque pas les notes
    try:
        return scraper.fetch_photo_data_url(session)
    except Exception as e:
        print(f"Photo de profil indisponible : {type(e).__name__}")
        return None


def _documents_page(session) -> tuple:
    """Renvoie (documents, {"ine", "email"}), ou (None, None)."""
    # Comme la photo, les documents ne doivent pas empêcher d'afficher les notes
    try:
        found, profile = documents.fetch_documents_page(session)
        return [d.public() for d in found], profile
    except Exception as e:
        print(f"Documents indisponibles : {type(e).__name__}")
        return None, None


def _logout(session) -> None:
    # Le réseau mobile peut couper ici : les notes déjà reçues restent valables
    try:
        auth.logout(session)
    except Exception as e:
        print(f"Déconnexion OASIS impossible : {type(e).__name__}")


def _error(message: str) -> dict:
    return {"ok": False, "error": message}
