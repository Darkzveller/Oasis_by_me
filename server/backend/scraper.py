"""
Récupération des pages brutes du portail OASIS.

Ce module ne fait AUCUN parsing : il se contente d'aller chercher du HTML.
L'extraction des notes est déléguée à un futur module parser.py, afin de
garder une séparation nette entre "aller chercher la donnée" (ce fichier)
et "comprendre la donnée" (le parsing).
"""

import base64
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .auth import OasisSession
from . import config


def fetch_page_html(oasis_session: OasisSession, codepage: str) -> str:
    """
    Récupère le fragment HTML d'une "codepage" du portail
    (ex: "MYMARKS" pour les notes, "MYCURSUS" pour le cursus, etc.).

    :param oasis_session: session authentifiée (voir auth.login)
    :param codepage: identifiant de la page côté OASIS
    :return: le HTML brut renvoyé par le serveur
    """
    params = {
        "targetProject": config.TARGET_PROJECT,
        "route": config.ROUTE_LOAD_PAGE,
        "codepage": codepage,
    }
    response = oasis_session.session.get(
        config.AJAX_ENDPOINT,
        params=params,
        headers=config.DEFAULT_HEADERS,
        timeout=20,
    )
    response.raise_for_status()
    return response.text


def fetch_marks_html(oasis_session: OasisSession) -> str:
    """Raccourci pour récupérer spécifiquement la page des notes (MYMARKS)."""
    return fetch_page_html(oasis_session, config.CODEPAGE_MARKS)


def fetch_photo_data_url(oasis_session: OasisSession) -> str | None:
    """
    Récupère la photo de profil affichée dans le menu du portail.

    La photo est renvoyée sous forme de "data URL" : le navigateur n'a pas
    accès à la session OASIS, et rien n'est ainsi enregistré sur le disque.

    :return: la photo encodée, ou None si le compte n'en a pas
    """
    home_url = f"{config.BASE_URL}/"
    page = oasis_session.session.get(home_url, timeout=15)
    page.raise_for_status()

    img = BeautifulSoup(page.text, "html.parser").select_one(".avatar img[src]")
    if img is None:
        return None

    photo_url = urljoin(home_url, img["src"])
    # La session authentifiée ne doit jamais être utilisée vers un autre site
    if urlparse(photo_url)[:2] != urlparse(config.BASE_URL)[:2]:
        return None

    photo = oasis_session.session.get(photo_url, timeout=15)
    photo.raise_for_status()
    mime = photo.headers.get("Content-Type", "").split(";")[0].strip().lower()
    if mime not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
        return None
    return f"data:{mime};base64,{base64.b64encode(photo.content).decode('ascii')}"
