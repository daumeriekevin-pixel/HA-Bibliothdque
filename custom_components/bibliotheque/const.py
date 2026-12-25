"""Constantes de l'intégration Bibliothèque."""

DOMAIN = "bibliotheque"
VERSION = "0.1.0"

CONF_PATHS = "paths"
CONF_KIND = "kind"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_TOKEN = "token"

KIND_FILMS = "films"
KIND_SERIES = "series"
KINDS = [KIND_FILMS, KIND_SERIES]

DEFAULT_SCAN_INTERVAL = 5  # minutes

EVENT_NEW_MEDIA = "bibliotheque_nouveau_media"
SIGNAL_UPDATED = "bibliotheque_updated"

FRONTEND_URL = "/bibliotheque_static/bibliotheque-card.js"
POSTER_URL = "/api/bibliotheque/poster/{entry_id}/{token}/{item_id}"
