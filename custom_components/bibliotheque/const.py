"""Constantes de l'intégration Bibliothèque."""

DOMAIN = "bibliotheque"
VERSION = "0.2.0"

CONF_PATHS = "paths"
CONF_KIND = "kind"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_TOKEN = "token"
CONF_PLEX = "plex_posters"

KIND_FILMS = "films"
KIND_SERIES = "series"
KINDS = [KIND_FILMS, KIND_SERIES]

DEFAULT_SCAN_INTERVAL = 5  # minutes
PLEX_REFRESH = 6 * 3600  # relecture complète de Plex, en secondes
PLEX_MISSING = 3600  # relecture tant que des titres n'ont pas d'affiche
PLEX_RETRY = 600  # nouvel essai après une erreur ou l'arrivée d'un nouveau titre
POSTER_CACHE_DIR = ".bibliotheque_affiches"

EVENT_NEW_MEDIA = "bibliotheque_nouveau_media"
SIGNAL_UPDATED = "bibliotheque_updated"

FRONTEND_URL = "/bibliotheque_static/bibliotheque-card.js"
POSTER_URL = "/api/bibliotheque/poster/{entry_id}/{token}/{item_id}"
