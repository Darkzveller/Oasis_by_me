"""
Serveur Flask minimal qui :
  1. Reçoit les identifiants OASIS via POST /api/login
  2. Se connecte au portail, récupère les notes, les parse
  3. Renvoie un JSON structuré à la page HTML frontend
  4. Garde la session OASIS en mémoire pour télécharger les documents,
     jusqu'à la déconnexion ou 20 minutes d'inactivité
"""

from flask import Flask, jsonify, request, send_file, send_from_directory
import io
import os
import secrets
import sys
import threading
import time

# Ajouter le dossier parent au path pour importer backend.*
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend import auth, documents, scraper
from backend.parser import parse_marks

app = Flask(__name__, static_folder='frontend', static_url_path='')


# ── Sessions OASIS ouvertes ───────────────────────────────────────────────────
# En mémoire seulement : jeton du cookie -> [session OASIS, dernière utilisation]

SESSION_COOKIE = 'oasis_session'
SESSION_MAX_IDLE = 20 * 60
_sessions = {}
_sessions_lock = threading.Lock()


def _logout_quietly(session):
    try:
        auth.logout(session)
    except Exception as e:
        app.logger.warning("Déconnexion OASIS impossible : %s", type(e).__name__)


def _keep_session(session) -> str:
    token = secrets.token_urlsafe(32)
    with _sessions_lock:
        _sessions[token] = [session, time.monotonic()]
    return token


def _current_session():
    """Session OASIS du navigateur, ou None. Ferme au passage les sessions inactives."""
    now = time.monotonic()
    with _sessions_lock:
        expired = [t for t, (_, used) in _sessions.items() if now - used > SESSION_MAX_IDLE]
        closed = [_sessions.pop(t)[0] for t in expired]
        entry = _sessions.get(request.cookies.get(SESSION_COOKIE, ''))
        if entry:
            entry[1] = now
    for session in closed:
        _logout_quietly(session)
    return entry[0] if entry else None


def _forget_session():
    with _sessions_lock:
        entry = _sessions.pop(request.cookies.get(SESSION_COOKIE, ''), None)
    if entry:
        _logout_quietly(entry[0])


# ── Servir le frontend ────────────────────────────────────────────────────────

@app.route('/')
def index():
    return send_from_directory('frontend', 'index.html')


# ── API ───────────────────────────────────────────────────────────────────────

@app.route('/api/login', methods=['POST'])
def api_login():
    """
    Body JSON : {"login": "...", "password": "..."}
    Retourne   : {"ok": true, "data": {...}} ou {"ok": false, "error": "..."}
    """
    body = request.get_json(force=True, silent=True) or {}
    identifiant = body.get('login', '').strip()
    mot_de_passe = body.get('password', '').strip()

    if not identifiant or not mot_de_passe:
        return jsonify(ok=False, error="Identifiant ou mot de passe manquant."), 400

    try:
        session = auth.login(identifiant, mot_de_passe)
    except auth.LoginError as e:
        return jsonify(ok=False, error=str(e)), 401
    except Exception as e:
        return jsonify(ok=False, error=f"Erreur réseau : {e}"), 503

    try:
        html = scraper.fetch_marks_html(session)
        data = parse_marks(html)
    except Exception as e:
        auth.logout(session)
        return jsonify(ok=False, error=f"Erreur lors de la récupération des notes : {e}"), 500

    # La photo ne sert qu'à la décoration : son absence ne bloque pas les notes
    try:
        photo = scraper.fetch_photo_data_url(session)
    except Exception as e:
        app.logger.warning("Photo de profil indisponible : %s", e)
        photo = None

    # Comme la photo, les documents ne doivent pas empêcher d'afficher les notes
    try:
        found, profile = documents.fetch_documents_page(session)
        docs = [d.public() for d in found]
    except Exception as e:
        app.logger.warning("Documents indisponibles : %s", type(e).__name__)
        docs = profile = None

    _forget_session()  # reconnexion sans être passé par "Se déconnecter"
    response = jsonify(ok=True, data=data, photo=photo, documents=docs, profile=profile)
    if docs:
        response.set_cookie(SESSION_COOKIE, _keep_session(session),
                            httponly=True, samesite='Strict')
    else:
        _logout_quietly(session)
    return response


@app.route('/api/documents/<document_id>')
def api_document(document_id):
    """Renvoie le fichier, ou {"ok": false, "error": "..."}"""
    session = _current_session()
    if session is None:
        return jsonify(ok=False, error="Session expirée. Reconnectez-vous."), 401
    try:
        doc = documents.download_document(session, document_id)
    except documents.DocumentError as e:
        return jsonify(ok=False, error=str(e)), 502
    except Exception as e:
        app.logger.warning("Téléchargement impossible : %s", type(e).__name__)
        return jsonify(ok=False, error="Impossible de joindre OASIS."), 503
    response = send_file(io.BytesIO(doc.content), mimetype=doc.mimetype,
                         as_attachment=True, download_name=doc.filename)
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.route('/api/logout', methods=['POST'])
def api_logout():
    _forget_session()
    response = jsonify(ok=True)
    response.delete_cookie(SESSION_COOKIE)
    return response


if __name__ == '__main__':
    print("Serveur OASIS démarré sur http://localhost:5000")
    app.run(debug=True, port=5000)
