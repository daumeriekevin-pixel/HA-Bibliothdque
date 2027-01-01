<p align="center"><img src="custom_components/jakeo/brand/icon.png" width="96" alt=""></p>

# Jakeo for Home Assistant

[Français](README.md) · **English**

Shows your films and series in Home Assistant by reading your NAS folders directly.
No account or token to enter: only files, plus your local Plex for the posters.

The setup screens are in English and French; the card itself is in French.

- **Poster wall**: a dashboard card, registered automatically.
- **Featured carousel**: what is in progress, otherwise the latest films added.
- **Details sheet on tap**: summary, duration, rating, a series' episodes, "Play" button.
- **Play on the TV**: through a Plex player, or through a Fire TV / Android TV.
- **Playback bar**: pause, ±30 s, stop, mute, with the title now playing.
- **New media detection**: one event per title, and a grouped summary per batch.
- **Several folders** per library, ticked in a list.
- **Sensors**: number of titles, latest addition, and a "Scan now" button.

<p align="center"><img src="docs/carrousel-rendu.png" width="420" alt="The card with the carousel and three strips"></p>

## Installation

1. In Home Assistant: Settings → System → Storage → **Add network storage**
   (usage "Media", SMB or NFS share of the NAS). The share appears under `/media/<name>`.
2. In HACS / Marketplace: add this repository as a custom repository (type *Integration*),
   install it, then restart Home Assistant.
3. Settings → Devices & services → **Add integration** → "Jakeo".
   Give a name, tick one or more folders, choose *Movies* or *Series*.

Folders can be changed later with the integration's **Configure** button.
Add the integration several times to get several libraries (films, series, cartoons…).

## Coming from "Bibliothèque"

Up to version 0.7.4 the integration was called `bibliotheque`. After the update and a restart,
open **Add integration** → "Jakeo": your libraries are carried over automatically, with their
settings, dates added and posters. Then replace `custom:bibliotheque-card` with
`custom:jakeo-card` in your dashboards, and `bibliotheque_…` with `jakeo_…` in the events of
your automations. The former `custom_components/bibliotheque` folder can then be deleted.

## Card

Three layouts: `grid` (grid with one tab per library), `row` (one scrolling strip) and
`rows` (one strip per library, with a shared search). The card can also be set up from its
visual editor.

- **Search** across all libraries, sort by date added or release date, "Unwatched" filter.
- **Carousel** (`hero`, in the `rows` layout): started titles, or failing that the twelve
  latest films added. Tap a side poster to centre it; tap the centre one to open its sheet.
  Below it: the time left, the progress and "Reprendre", which resumes the title on the TV.
- **Aurore style**: the card has its own dark colours, whatever the theme.
- **Random**: suggests an unwatched title.
- **Refresh**: Plex scans its folders, then the library is re-read.

```yaml
type: custom:jakeo-card
title: Bibliothèque   # optional
library: Films        # optional: a single library; empty = all, with tabs
sort: recent          # recent (date added) | release (release date) | title
show_sort: true       # "Latest additions / Latest releases" buttons
show_resume: true     # rows: "Resume" strip (started films and episodes)
show_random: true     # "Random" button (an unwatched title)
sessions: sensor.plex_serveur   # title now playing, shown in the playback bar
show_refresh: true    # "Refresh" button: Plex scans its folders, then everything is re-read
show_player: true     # playback bar at the bottom: pause, ±30 s, stop, mute
layout: grid          # grid | row (scrolling strip) | rows (one strip per library,
                      #   with a shared search)
hero: false           # rows: featured carousel (in progress, otherwise latest films)
fit_height: false     # rows: size the posters to fit the screen height; if they would get too
                      #   small, normal sizes and the page scrolls
max: 60               # optional
poster_width: 130     # minimum poster width, in px
new_days: 7           # how long the "New" badge stays (0 = never)
show_titles: true
show_tabs: true
show_search: true
show_unseen: true     # "Unwatched" button
# "Play" button (titles known to Plex):
player: media_player.plex_tv            # media player from the Plex integration
launcher: media_player.firetv           # optional: device to wake when Plex is closed
launcher_source: com.plexapp.android    # app to open on it
volume: media_player.home_cinema        # optional: sound device, for the bar's volume control
scan_button: button.plex_scan_clients   # optional: Plex "Scan clients" button
```

## Plex

If the Plex integration is set up in Home Assistant, its connection is reused (nothing to
enter). Each title is matched to its Plex entry by file name, then by title and year; series
by folder name. Plex provides the poster, summary, duration, rating and "watched" status,
re-read every 30 minutes. The option can be turned off in **Configure**.

### Play on the TV

The "Play" button uses the Plex player set in `player`. If that player is not available
(recent versions of Plex for Android TV no longer advertise themselves as a player), the
card goes through the `launcher` device, which must come from the **Android Debug Bridge**
integration (Fire TV, Android TV): it opens Plex if needed, then starts the title.

In both cases, "Resume" restarts the title where Plex left it: the position is asked from
Plex again when playback is launched.

## YouTube

The `custom:jakeo-youtube-card` card shows the latest videos from your subscriptions **in
publication order**, all channels together, with no recommendations and no shuffling.

- Accounts and their channels come from Home Assistant's **YouTube** integration
  (Settings → Devices & services → Add integration → YouTube): tick the channels to follow
  there. One account per person; the card lets you switch between them.
- Videos are read from each channel's public feed (15 per channel, Shorts left out), re-read
  at most every quarter of an hour. No extra key or quota.
- A carousel of the latest videos, a "Subscriptions" strip, then a "By channel" strip with one
  chip per channel. Videos published since your last visit are marked "Nouveau".
- A tap opens the sheet: "Lire sur la télé" sends the video to the YouTube app of an
  Android TV / Fire TV device ("Android Debug Bridge" integration), "Ouvrir dans YouTube"
  opens it on the device in your hand.

```yaml
type: custom:jakeo-youtube-card
launcher: media_player.firetv        # optional: device for "Lire sur la télé"
app: com.amazon.firetv.youtube       # app that plays the video on the TV (default value)
account: First name                  # optional: forces one account, no choice on the card
max: 40                              # videos per strip
days: 30                             # carousel and "Subscriptions": last days (0 = all)
video_width: 205                     # thumbnail width, in pixels
hero: true                           # carousel of the latest videos
show_random: true                    # "Au hasard" button: a random unseen video
player: media_player.plex_…          # optional: the Plex player, as on the poster card
volume: media_player.home_cinema     # optional: sound device, for the bar's volume control
```

The card editor offers the official YouTube app and [SmartTube](https://github.com/yuliskov/SmartTube):
`org.smarttube.stable`, `org.smarttube.beta` or `app.smarttube.fdroid` depending on the build.
Keep playback notifications enabled in SmartTube: without them it no longer announces what it
plays (no title in the bar, no seen videos).
SmartTube switches to the account shown by the card when the video is launched, if that account has
the same name there as in the YouTube integration. With "Tous" it is the account that follows the
channel; when several do, SmartTube keeps its own. Turn off "Show account selection on boot" in its
settings, otherwise it still asks.

## Now playing

When `launcher` comes from the **Android Debug Bridge** integration, Jakeo asks the device what
it is playing (title, author, state, position), every 30 seconds while a card is displayed.
It only reads: nothing is started or interrupted.

- The playback bar is the same on both cards: it shows what the TV is playing, film, episode
  or YouTube video, even when started with the remote, with its thumbnail. Give both cards the same `launcher`
  and `player`.
- With the `volume` option, the bar gets a sound button: it opens a small popup with the volume
  slider, its percentage and mute. Pick the device your sound comes out of (speakers,
  amplifier, soundbar, TV): any media player that can set its volume works. Without the
  option, the bar keeps the mute button of the device that is playing.
- The poster or thumbnail of what is playing has an orange frame, with "En lecture" or
  "En pause" below it. The bar takes the dominant colour of its picture.
- A YouTube video watched for at least three minutes on the TV, then left, becomes "seen": it
  leaves the carousel and the "Subscriptions" strip. The "Vues" button shows them again; the
  sheet lets you mark a video as seen or put it back. The device does not give the length of a
  YouTube video: no progress line, and "seen" does not mean "watched to the end".

## Folders to ignore

In **Configure**, "Folders or files to ignore" accepts names (case-insensitive) and the
`*` wildcard, for example `*Bumpers` or `Trivia`.

## Posters

Two sources, in this order:

1. **Images next to the videos** (table below).
2. **Plex**, for titles with no local image. Each poster is downloaded once, in a small
   size, to `/config/.jakeo_affiches`, and stays displayed if Plex is stopped.

Recognised local images:

| Case | Recognised files (`.jpg`, `.jpeg`, `.png`, `.webp`) |
|---|---|
| Film | `<film name>-poster.jpg` or `<film name>.jpg` |
| Film alone in its folder | also `poster.jpg`, `folder.jpg`, `cover.jpg`, `movie.jpg` |
| Series | `poster.jpg`, `folder.jpg`, `cover.jpg` in the series folder |

With no image and no match in Plex, the card shows a coloured tile with the title.

## Automation

The `jakeo_nouveau_media` event carries `library`, `type` (`film`, `serie`, `episode`),
`title`, `year`, `path`, `episodes` and `poster`.

```yaml
triggers:
  - trigger: event
    event_type: jakeo_nouveau_media
actions:
  - action: notify.notify
    data:
      message: "New in {{ trigger.event.data.library }}: {{ trigger.event.data.title }}"
```

`poster` is a relative address, usable as the image of a mobile app notification; it is
empty if Plex does not know the file yet.

Content already present at the first scan of a folder is not announced. If the NAS is off,
the sensors become "unavailable" and nothing is announced when it comes back.

## Grouped summary of new media

Besides `jakeo_nouveau_media` (one event per title), the integration sends
`jakeo_nouveautes` once per batch of additions, after 90 seconds without a new one.
Its data: `count`, `title`, `message`, `poster`, `libraries` and `items`. One notification
is then enough; `title` and `message` are written in French.

```yaml
triggers:
  - trigger: event
    event_type: jakeo_nouveautes
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "{{ trigger.event.data.title }}"
      message: "{{ trigger.event.data.message }}"
```

## Tests

```
pip install pytest-homeassistant-custom-component Pillow
pytest
```
