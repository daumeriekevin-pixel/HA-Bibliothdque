# Bibliothèque pour Home Assistant

Affiche vos films et séries dans Home Assistant en lisant directement les dossiers de votre NAS.
Aucun compte ni jeton à saisir : uniquement des fichiers, et votre Plex local pour les affiches.

- **Mur de jaquettes** : une carte de tableau de bord, enregistrée automatiquement.
- **Détection des nouveautés** : chaque nouveau film déclenche l'événement `bibliotheque_nouveau_media`.
- **Plusieurs dossiers** par bibliothèque, à cocher dans une liste.
- **Capteurs** : nombre de titres, dernier ajout, et un bouton « Scanner maintenant ».

## Installation

1. Dans Home Assistant : Paramètres → Système → Stockage → **Ajouter un stockage réseau**
   (usage « Média », partage SMB ou NFS du NAS). Le partage apparaît sous `/media/<nom>`.
2. Dans HACS / Marketplace : ajouter ce dépôt comme dépôt personnalisé (type *Intégration*),
   l'installer, puis redémarrer Home Assistant.
3. Paramètres → Appareils et services → **Ajouter une intégration** → « Bibliothèque ».
   Donnez un nom, cochez un ou plusieurs dossiers, choisissez *Films* ou *Séries*.

Les dossiers se modifient ensuite par le bouton **Configurer** de l'intégration.
Ajoutez l'intégration plusieurs fois pour avoir plusieurs bibliothèques (Films, Séries, Dessins animés…).

## Carte

```yaml
type: custom:bibliotheque-card
title: Films
library: Films        # facultatif : nom d'une bibliothèque, vide = toutes
sort: recent          # recent | title
max: 60               # facultatif
poster_width: 130     # largeur minimale d'une affiche, en px
new_days: 7           # durée du badge « Nouveau » (0 = jamais)
show_titles: true
```

## Jaquettes

Deux sources, dans cet ordre :

1. **Les images à côté des vidéos** (tableau ci-dessous).
2. **Plex**, pour les titres sans image locale : si l'intégration Plex est configurée dans
   Home Assistant, sa connexion est réutilisée (rien à saisir). Les titres sont associés par
   nom de fichier, puis par titre et année. Chaque affiche est téléchargée une seule fois,
   en petit format, dans `/config/.bibliotheque_affiches`, et reste affichée si Plex est arrêté.
   L'option « Affiches depuis Plex » se désactive dans **Configurer**.

Images locales reconnues :

| Cas | Fichiers reconnus (`.jpg`, `.jpeg`, `.png`, `.webp`) |
|---|---|
| Film | `<nom du film>-poster.jpg` ou `<nom du film>.jpg` |
| Film seul dans son dossier | aussi `poster.jpg`, `folder.jpg`, `cover.jpg`, `movie.jpg` |
| Série | `poster.jpg`, `folder.jpg`, `cover.jpg` dans le dossier de la série |

Sans image ni correspondance dans Plex, la carte affiche une tuile colorée avec le titre.

## Automatisation

L'événement `bibliotheque_nouveau_media` contient `library`, `type` (`film`, `serie`, `episode`),
`title`, `year`, `path`, `episodes` et `poster`.

```yaml
triggers:
  - trigger: event
    event_type: bibliotheque_nouveau_media
actions:
  - action: notify.notify
    data:
      message: "Nouveau dans {{ trigger.event.data.library }} : {{ trigger.event.data.title }}"
```

Le contenu déjà présent lors du premier scan d'un dossier n'est pas annoncé. Si le NAS est
éteint, les capteurs passent « indisponible » et rien n'est annoncé à son retour.

## Tests

```
pip install pytest-homeassistant-custom-component Pillow
pytest
```
