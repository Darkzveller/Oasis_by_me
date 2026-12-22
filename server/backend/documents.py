"""
Lecture de la page "Mes documents" d'OASIS : documents, numéro INE et adresse
mail universitaire.

OASIS ne donne pas de lien direct vers les fichiers. Chaque lien de la page
déclenche, en JavaScript, un export en trois appels que l'on reproduit ici :
  1. "upload"   : envoie les paramètres, renvoie un identifiant d'opération
  2. "process"  : génère le fichier, renvoie son nom temporaire
                  (flux d'événements "data: {...}")
  3. "download" : renvoie le fichier

La page contient aussi des données personnelles (INE, empreinte du mot de
passe...) : son HTML ne doit être ni enregistré, ni journalisé, ni transmis.
"""

import json
import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

from . import config, scraper
from .auth import OasisSession


class DocumentError(Exception):
    """Levée quand un document ne peut pas être récupéré."""


@dataclass
class Document:
    id: str            # stable d'un chargement de la page à l'autre
    year: str          # "2025-2026"
    section: str       # "Bulletins en français"
    name: str          # "Bulletin du Semestre 5"
    # Paramètres internes de l'export, à ne pas envoyer au navigateur
    operation: dict = field(repr=False)
    data: dict = field(repr=False)
    token: str = field(repr=False)

    def public(self) -> dict:
        return {"id": self.id, "year": self.year,
                "section": self.section, "name": self.name}


@dataclass
class DownloadedFile:
    filename: str
    mimetype: str
    content: bytes = field(repr=False)


# ── Lecture de la page ────────────────────────────────────────────────────────

_LINK_ID = re.compile(r"setupLinkWithEventSource\('([^']+)'")
_OPTIONS = re.compile(
    r"data:\s*(\{.*?\}|\[\s*\])\s*,\s*useEventSource:\s*true\s*,\s*token:\s*'([^']*)'",
    re.S,
)
_OPERATION_KEYS = ("serverOperationType", "tableName", "code", "className", "operationUid")


def parse_documents(html: str) -> list[Document]:
    """Extrait les documents réellement disponibles, dans l'ordre de la page."""
    soup = BeautifulSoup(html, "html.parser")
    documents = []
    for script in soup.find_all("script"):
        text = script.string or ""
        link_id = _LINK_ID.search(text)
        options = _OPTIONS.search(text)
        link = soup.find("a", id=link_id.group(1)) if link_id else None
        if link is None or options is None:
            continue

        operation = {}
        for key in _OPERATION_KEYS:
            value = re.search(rf"\b{key}:\s*'([^']*)'", text)
            if value:
                operation[key] = value.group(1).replace("\\\\", "\\")
        if len(operation) != len(_OPERATION_KEYS):
            continue

        year = _text(link.find_previous("h2"))
        kind = operation["className"].rsplit("\\", 1)[-1]
        documents.append(Document(
            id=re.sub(r"[^\w-]", "", f"{year}-{kind}"),
            year=year,
            # "angais" est une faute de frappe du portail
            section=_text(link.find_previous("div", class_="separator")).replace("angais", "anglais"),
            name=_name(link),
            operation=operation,
            data=json.loads(options.group(1)) or {},
            token=options.group(2),
        ))
    return documents


_FORM_DATA = re.compile(r"initializeForm\('FormMYDOCUMENTS',\s*'MYDOCUMENTS',\s*\d+,\s*(?=\{)")


def parse_profile(html: str) -> dict:
    """
    Extrait le numéro INE et l'adresse mail universitaire.

    Ils viennent des données du formulaire, qui contiennent bien d'autres
    informations sensibles : seuls ces deux champs doivent en sortir.
    """
    profile = {"ine": "", "email": ""}
    for match in _FORM_DATA.finditer(html):
        try:
            values, _ = json.JSONDecoder().raw_decode(html, match.end())
        except ValueError:
            continue
        # La première année affichée est la plus récente
        for name, key in (("ine", "INE"), ("email", "MAIL")):
            profile[name] = profile[name] or str(values.get(key) or "").strip()
    return profile


def _text(tag) -> str:
    return " ".join(tag.get_text(" ", strip=True).split()) if tag else ""


def _name(link) -> str:
    text = _text(link)
    if text.lower() in ("", "télécharger"):
        group = link.find_parent("div", class_="form-group")
        return _text(group.find("label") if group else None) or "Document"
    text = re.sub(r"^Exporter (le |la |les |l')?", "", text)
    return text[:1].upper() + text[1:]


# ── Appels à OASIS ────────────────────────────────────────────────────────────

def fetch_documents_page(oasis_session: OasisSession) -> tuple[list[Document], dict]:
    """Renvoie (documents disponibles, {"ine": ..., "email": ...}) en un seul appel."""
    html = scraper.fetch_page_html(oasis_session, config.CODEPAGE_DOCUMENTS)
    return parse_documents(html), parse_profile(html)


def list_documents(oasis_session: OasisSession) -> list[Document]:
    return fetch_documents_page(oasis_session)[0]


def download_document(oasis_session: OasisSession, document_id: str) -> DownloadedFile:
    """
    Génère puis télécharge un document.

    La page est relue à chaque fois : elle fournit des jetons frais.
    """
    document = next(
        (d for d in list_documents(oasis_session) if d.id == document_id), None)
    if document is None:
        raise DocumentError("Document introuvable sur OASIS. Reconnectez-vous puis réessayez.")

    http = oasis_session.session
    upload = http.post(
        config.AJAX_ENDPOINT,
        params=_params(config.ROUTE_EXPORT_UPLOAD),
        data={**document.data, "token": document.token},
        headers=config.DEFAULT_HEADERS,
        timeout=20,
    )
    upload.raise_for_status()
    prepared = _json(upload.text)
    if not prepared.get("success") or not prepared.get("uid"):
        raise DocumentError(prepared.get("text") or "OASIS a refusé la demande.")

    result = _process(http, document, prepared["uid"])

    response = http.get(
        config.AJAX_ENDPOINT,
        params=_params(
            config.ROUTE_EXPORT_DOWNLOAD,
            tmpFileName=result["tmp_file_name"],
            generatedFileName=result["filename"],
            token=result["token"],
            operationUid=document.operation["operationUid"],
        ),
        headers={"Referer": config.DEFAULT_HEADERS["Referer"]},
        timeout=60,
    )
    response.raise_for_status()
    # Une erreur OASIS arrive en HTML avec un statut 200 : ce n'est pas le fichier
    if "attachment" not in response.headers.get("Content-Disposition", "").lower():
        raise DocumentError("OASIS n'a pas renvoyé le fichier.")
    return DownloadedFile(
        filename=result["filename"],
        mimetype=response.headers.get("Content-Type", "application/octet-stream").split(";")[0],
        content=response.content,
    )


def _process(http, document: Document, uid: str) -> dict:
    """Lance la génération et attend l'événement final."""
    with http.get(
        config.AJAX_ENDPOINT,
        params=_params(config.ROUTE_EXPORT_PROCESS, **document.operation,
                       eventSource="true", uid=uid, token=document.token),
        headers={**config.DEFAULT_HEADERS, "Accept": "text/event-stream"},
        stream=True,
        timeout=60,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith(b"data:"):
                continue
            event = _json(line[5:].decode("utf-8"))
            if event.get("type") == "failure":
                raise DocumentError(event.get("text") or "OASIS n'a pas pu générer le document.")
            if event.get("type") == "success":
                if all(event.get(k) for k in ("tmp_file_name", "filename", "token")):
                    return event
                break
    raise DocumentError("OASIS n'a pas pu générer le document.")


def _params(route: str, **extra) -> dict:
    return {"targetProject": config.TARGET_PROJECT, "route": route, **extra}


def _json(text: str) -> dict:
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    if not isinstance(value, dict):
        raise DocumentError("Réponse inattendue d'OASIS.")
    return value
