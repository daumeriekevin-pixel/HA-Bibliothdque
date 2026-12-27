"""Constantes de l'intégration Jakeo."""

DOMAIN = "jakeo"
VERSION = "0.10.0"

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
POSTER_CACHE_DIR = ".jakeo_affiches"

EVENT_NEW_MEDIA = "jakeo_nouveau_media"
EVENT_SUMMARY = "jakeo_nouveautes"  # un résumé par lot d'ajouts
SUMMARY_DELAY = 90  # secondes sans nouvel ajout avant d'envoyer le résumé
SIGNAL_UPDATED = "jakeo_updated"
SIGNAL_NOW = "jakeo_now"  # ce que joue un appareil a été relu

FRONTEND_URL = "/jakeo_static/jakeo-card.js"
POSTER_URL = "/api/jakeo/poster/{entry_id}/{token}/{item_id}"
