"""Constantes de l'intégration Bibliothèque."""

DOMAIN = "bibliotheque"
VERSION = "0.6.0"

CONF_PATHS = "paths"
CONF_KIND = "kind"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_TOKEN = "token"
CONF_PLEX = "plex_posters"
CONF_EXCLUDE = "exclude"

KIND_FILMS = "films"
KIND_SERIES = "series"
KINDS = [KIND_FILMS, KIND_SERIES]

DEFAULT_SCAN_INTERVAL = 5  # minutes
PLEX_REFRESH = 1800  # relecture de Plex (affiches, statut « vu »), en secondes
PLEX_RETRY = 600  # nouvel essai après une erreur ou l'arrivée d'un nouveau titre
PLEX_RESCAN = 45  # attente après « Actualiser », le temps que Plex analyse ses dossiers
PLEX_SHARE = 600  # durée pendant laquelle les bibliothèques partagent une lecture
POSTER_CACHE_DIR = ".bibliotheque_affiches"

EVENT_NEW_MEDIA = "bibliotheque_nouveau_media"
EVENT_SUMMARY = "bibliotheque_nouveautes"  # un résumé par lot d'ajouts
SUMMARY_DELAY = 90  # secondes sans nouvel ajout avant d'envoyer le résumé
SIGNAL_UPDATED = "bibliotheque_updated"

FRONTEND_URL = "/bibliotheque_static/bibliotheque-card.js"
POSTER_URL = "/api/bibliotheque/poster/{entry_id}/{token}/{item_id}"
