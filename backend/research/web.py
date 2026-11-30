"""Récupération de pages web, avec garde contre les requêtes vers le réseau interne (SSRF)."""
import ipaddress
import os
import socket
from urllib.parse import urljoin, urlparse

import requests

MAX_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 3
TIMEOUT = 10


class UnsafeURL(ValueError):
    pass


def _check_host(host: str):
    if os.environ.get("ALLOW_PRIVATE_URLS") == "1":
        return
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        raise UnsafeURL(f"Hôte introuvable : {host}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise UnsafeURL("Adresse non publique refusée")


def check_url(url: str) -> str:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise UnsafeURL("Seules les URL http(s) sont acceptées")
    if p.username or p.password:
        raise UnsafeURL("Identifiants dans l'URL refusés")
    _check_host(p.hostname)
    return url


def fetch(url: str):
    """Renvoie (url finale, content-type, octets). Chaque redirection est revalidée."""
    for _ in range(MAX_REDIRECTS + 1):
        check_url(url)
        r = requests.get(url, stream=True, timeout=TIMEOUT, allow_redirects=False, headers={"User-Agent": "TurboChat/1.1"})
        if r.is_redirect and r.headers.get("location"):
            url = urljoin(url, r.headers["location"])
            r.close()
            continue
        r.raise_for_status()
        ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
        if ctype not in ("text/html", "text/plain", "text/markdown", "application/pdf", "application/xhtml+xml"):
            raise UnsafeURL(f"Type de contenu non pris en charge : {ctype or 'inconnu'}")
        data = bytearray()
        for part in r.iter_content(65536):
            data.extend(part)
            if len(data) > MAX_BYTES:
                raise UnsafeURL("Page trop volumineuse")
        return url, ctype, bytes(data)
    raise UnsafeURL("Trop de redirections")
