<p align="center"><img src="custom_components/jakeo/brand/icon.png" width="96" alt=""></p>

# Jakeo pour Home Assistant

**Français** · [English](README.en.md)

Affiche vos films et séries dans Home Assistant en lisant directement les dossiers de votre NAS.
Aucun compte ni jeton à saisir : uniquement des fichiers, et votre Plex local pour les affiches.

- **Mur de jaquettes** : une carte de tableau de bord, enregistrée automatiquement.
- **Carrousel en vedette** : les lectures en cours, sinon les derniers films ajoutés.
- **Fiche au toucher** : résumé, durée, note, épisodes d'une série, bouton « Lire ».
- **Lecture sur la télé** : par un lecteur Plex, ou par une Fire TV / Android TV.
- **Barre de lecture** : pause, ±30 s, stop, muet, avec le titre en cours.
- **Détection des nouveautés** : un événement par titre, et un résumé groupé par lot.
- **Plusieurs dossiers** par bibliothèque, à cocher dans une liste.
- **Capteurs** : nombre de titres, dernier ajout, et un bouton « Scanner maintenant ».

<p align="center"><img src="docs/carrousel-rendu.png" width="420" alt="La carte avec le carrousel et trois bandes"></p>

## Installation

1. Dans Home Assistant : Paramètres → Système → Stockage → **Ajouter un stockage réseau**
   (usage « Média », partage SMB ou NFS du NAS). Le partage apparaît sous `/media/<nom>`.
2. Dans HACS / Marketplace : ajouter ce dépôt comme dépôt personnalisé (type *Intégration*),
   l'installer, puis redémarrer Home Assistant.
3. Paramètres → Appareils et services → **Ajouter une intégration** → « Jakeo ».
   Donnez un nom, cochez un ou plusieurs dossiers, choisissez *Films* ou *Séries*.

Les dossiers se modifient ensuite par le bouton **Configurer** de l'intégration.
Ajoutez l'intégration plusieurs fois pour avoir plusieurs bibliothèques (Films, Séries, Dessins animés…).

## Venir de « Bibliothèque »

Jusqu'à la version 0.7.4, l'intégration s'appelait `bibliotheque`. Après la mise à jour et un
redémarrage, ouvrez **Ajouter une intégration** → « Jakeo » : vos bibliothèques sont reprises
automatiquement, avec leurs réglages, leurs dates d'ajout et leurs affiches. Remplacez ensuite
`custom:bibliotheque-card` par `custom:jakeo-card` dans vos tableaux de bord, et
`bibliotheque_…` par `jakeo_…` dans les événements de vos automatisations. L'ancien dossier
`custom_components/bibliotheque` peut alors être supprimé.

## Carte

Trois présentations : `grid` (grille avec onglets par bibliothèque), `row` (une bande
défilante) et `rows` (une bande par bibliothèque, avec une recherche commune). La carte se
règle aussi depuis son éditeur visuel.

- **Recherche** dans toutes les bibliothèques, tri par date d'ajout ou de sortie, filtre « Non vus ».
- **Carrousel** (`hero`, en présentation `rows`) : les titres commencés, ou à défaut les douze
  derniers films ajoutés. Toucher une affiche voisine la centre ; toucher celle du centre ouvre sa fiche.
  Dessous : le temps restant, la progression et « Reprendre », qui relance le titre sur la télé.
- **Style Aurore** : la carte a ses propres couleurs, sombres, quel que soit le thème.
- **Au hasard** : propose un titre non vu.
- **Actualiser** : Plex analyse ses dossiers, puis la bibliothèque est relue.

```yaml
type: custom:jakeo-card
title: Bibliothèque   # facultatif
library: Films        # facultatif : une seule bibliothèque ; vide = toutes, avec onglets
sort: recent          # recent (ajout) | release (sortie) | title
show_sort: true       # boutons « Derniers ajouts / Dernières sorties »
show_resume: true     # rows : bande « Reprendre » (films et épisodes commencés)
show_random: true     # bouton « Au hasard » (un titre non vu)
sessions: sensor.plex_serveur   # titre en cours dans la barre de lecture
show_refresh: true    # bouton « Actualiser » : Plex analyse ses dossiers, puis tout est relu
show_player: true     # barre de lecture en bas : pause, ±30 s, stop, muet
layout: grid          # grid | row (bande défilante) | rows (une bande par bibliothèque,
                      #   avec une recherche commune)
hero: false           # rows : carrousel en vedette (lectures en cours, sinon derniers films)
fit_height: false     # rows : ajuste la taille des affiches à la hauteur de l'écran ; si elles
                      #   devenaient trop petites, tailles normales et page qui défile
max: 60               # facultatif
poster_width: 130     # largeur minimale d'une affiche, en px
new_days: 7           # durée du badge « Nouveau » (0 = jamais)
show_titles: true
show_tabs: true
show_search: true
show_unseen: true     # bouton « Non vus »
# Bouton « Lire » (titres connus de Plex) :
player: media_player.plex_tv            # lecteur de l'intégration Plex
launcher: media_player.firetv           # facultatif : appareil à allumer si Plex est fermé
launcher_source: com.plexapp.android    # application à y ouvrir
volume: media_player.home_cinema        # facultatif : appareil du son, pour le volume de la barre
scan_button: button.plex_scan_clients   # facultatif : bouton Plex « Scanner les clients »
```

## Plex

Si l'intégration Plex est configurée dans Home Assistant, sa connexion est réutilisée
(rien à saisir). Chaque titre est associé à sa fiche Plex par nom de fichier, puis par titre
et année ; les séries par nom de dossier. Plex fournit l'affiche, le résumé, la durée, la note
et le statut « vu », relus toutes les 30 minutes. L'option se désactive dans **Configurer**.

### Lecture sur la télé

Le bouton « Lire » utilise le lecteur Plex indiqué dans `player`. Si ce lecteur n'est pas
disponible (les versions récentes de Plex pour Android TV ne s'annoncent plus comme lecteur),
la carte passe par l'appareil `launcher`, qui doit venir de l'intégration **Android Debug
Bridge** (Fire TV, Android TV) : elle ouvre Plex si besoin, puis lance le titre.

Dans les deux cas, « Reprendre » relance le titre là où Plex l'a laissé : la position est
redemandée à Plex au moment de lancer la lecture.

## YouTube

La carte `custom:jakeo-youtube-card` affiche les dernières vidéos de vos abonnements **dans
l'ordre de publication**, toutes chaînes réunies, sans recommandations ni mélange.

- Les comptes et leurs chaînes viennent de l'intégration **YouTube** de Home Assistant
  (Paramètres → Appareils et services → Ajouter une intégration → YouTube) : cochez-y les
  chaînes à suivre. Un compte par personne ; la carte permet de passer de l'un à l'autre.
- Les vidéos sont lues dans le flux public de chaque chaîne (15 par chaîne, vidéos courtes
  écartées), relu au plus tous les quarts d'heure. Aucune clé ni quota supplémentaire.
- Un carrousel des dernières vidéos, une bande « Abonnements », puis une bande « Par chaîne »
  avec une bulle par chaîne. Les vidéos sorties depuis votre dernière visite portent « Nouveau ».
- Un appui ouvre la fiche : « Lire sur la télé » envoie la vidéo à l'appli YouTube d'un appareil
  Android TV / Fire TV (intégration « Android Debug Bridge »), « Ouvrir dans YouTube » l'ouvre
  sur l'appareil que vous tenez.

```yaml
type: custom:jakeo-youtube-card
launcher: media_player.firetv        # facultatif : appareil pour « Lire sur la télé »
app: com.amazon.firetv.youtube       # appli qui lit la vidéo sur la télé (valeur par défaut)
account: Prénom                      # facultatif : impose un compte, sans choix sur la carte
max: 40                              # vidéos par bande
days: 30                             # carrousel et « Abonnements » : derniers jours (0 = tout)
video_width: 205                     # largeur d'une vignette, en pixels
hero: true                           # carrousel des dernières vidéos
show_random: true                    # bouton « Au hasard » : une vidéo non vue tirée au sort
player: media_player.plex_…          # facultatif : le lecteur Plex, comme sur la carte des jaquettes
volume: media_player.home_cinema     # facultatif : appareil du son, pour le volume de la barre
```

L'éditeur de la carte propose l'appli YouTube officielle et [SmartTube](https://github.com/yuliskov/SmartTube) :
`org.smarttube.stable`, `org.smarttube.beta` ou `app.smarttube.fdroid` selon la version installée.
Dans SmartTube, laissez les notifications de lecture activées : sans elles, il n'annonce plus
ce qu'il joue (ni titre dans la barre, ni vidéos vues).
SmartTube passe sur le compte affiché par la carte quand la vidéo est lancée, si ce compte y porte
le même nom que dans l'intégration YouTube. Avec « Tous », c'est le compte qui suit la chaîne ; si
plusieurs la suivent, SmartTube garde le sien. Désactivez dans ses réglages « Sélection du compte au
démarrage », sinon il pose quand même la question.

## Lecture en cours

Quand `launcher` vient de l'intégration **Android Debug Bridge**, Jakeo demande à l'appareil ce
qu'il joue (titre, auteur, état, position), toutes les 30 secondes tant qu'une carte est
affichée. C'est une simple lecture : rien n'est lancé ni interrompu.

- La barre de lecture est la même sur les deux cartes : elle montre ce qui joue sur la télé,
  film, épisode ou vidéo YouTube, même lancé à la télécommande, avec sa miniature. Donnez les mêmes `launcher` et
  `player` aux deux cartes.
- Avec l'option `volume`, la barre porte un bouton de son : il ouvre une petite fenêtre avec le
  curseur de volume, son pourcentage et le muet. Choisissez l'appareil qui sort le son chez
  vous (enceintes, ampli, barre de son, télé) : tout lecteur multimédia qui sait régler son
  volume convient. Sans cette option, la barre garde le bouton muet de l'appareil qui joue.
- L'affiche ou la vignette de ce qui joue est encadrée en orange, avec « En lecture » ou
  « En pause » dessous. La barre prend la couleur dominante de son image.
- Une vidéo YouTube regardée au moins trois minutes sur la télé, puis quittée, devient « vue » :
  elle sort du carrousel et de la bande « Abonnements ». Le bouton « Vues » les réaffiche ; la
  fiche permet de marquer une vidéo vue ou de la remettre dans le fil. L'appareil ne donne pas
  la durée d'une vidéo YouTube : pas de barre de progression, et « vue » ne veut pas dire
  « regardée jusqu'au bout ».

## Dossiers à ignorer

Dans **Configurer**, « Dossiers ou fichiers à ignorer » accepte des noms (sans tenir compte
des majuscules) et le joker `*`, par exemple `*Bumpers` ou `Trivia`.

## Jaquettes

Deux sources, dans cet ordre :

1. **Les images à côté des vidéos** (tableau ci-dessous).
2. **Plex**, pour les titres sans image locale. Chaque affiche est téléchargée une seule
   fois, en petit format, dans `/config/.jakeo_affiches`, et reste affichée si Plex
   est arrêté.

Images locales reconnues :

| Cas | Fichiers reconnus (`.jpg`, `.jpeg`, `.png`, `.webp`) |
|---|---|
| Film | `<nom du film>-poster.jpg` ou `<nom du film>.jpg` |
| Film seul dans son dossier | aussi `poster.jpg`, `folder.jpg`, `cover.jpg`, `movie.jpg` |
| Série | `poster.jpg`, `folder.jpg`, `cover.jpg` dans le dossier de la série |

Sans image ni correspondance dans Plex, la carte affiche une tuile colorée avec le titre.

## Automatisation

L'événement `jakeo_nouveau_media` contient `library`, `type` (`film`, `serie`, `episode`),
`title`, `year`, `path`, `episodes` et `poster`.

```yaml
triggers:
  - trigger: event
    event_type: jakeo_nouveau_media
actions:
  - action: notify.notify
    data:
      message: "Nouveau dans {{ trigger.event.data.library }} : {{ trigger.event.data.title }}"
```

`poster` est une adresse relative, utilisable comme image d'une notification de l'application
mobile ; elle est vide si Plex ne connaît pas encore le fichier.

Le contenu déjà présent lors du premier scan d'un dossier n'est pas annoncé. Si le NAS est
éteint, les capteurs passent « indisponible » et rien n'est annoncé à son retour.

## Résumé groupé des nouveautés

En plus de `jakeo_nouveau_media` (un événement par titre), l'intégration
envoie `jakeo_nouveautes` une fois par lot d'ajouts, après 90 secondes
sans nouvel ajout. Ses données : `count`, `title`, `message`, `poster`,
`libraries` et `items`. Une seule notification suffit donc :

```yaml
triggers:
  - trigger: event
    event_type: jakeo_nouveautes
actions:
  - action: notify.mobile_app_mon_telephone
    data:
      title: "{{ trigger.event.data.title }}"
      message: "{{ trigger.event.data.message }}"
```

## Tests

```
pip install pytest-homeassistant-custom-component Pillow
pytest
```
