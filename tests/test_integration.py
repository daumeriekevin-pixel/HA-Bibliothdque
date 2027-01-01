from datetime import timedelta

from PIL import Image
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from homeassistant.config_entries import SOURCE_USER
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from custom_components.jakeo.const import DOMAIN, EVENT_NEW_MEDIA


def touch(path, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


async def _tick(hass, minutes=6):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes))
    await hass.async_block_till_done(wait_background_tasks=True)


async def _create(hass, *paths, kind="films", exclude=None):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Films", "paths": [str(p) for p in paths], "kind": kind, "scan_interval": 5,
         "plex_posters": True, "exclude": exclude or []},
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


async def test_flow_bad_path(hass, tmp_path):
    result = await _create(hass, tmp_path / "absent")
    assert result["type"] == "form"
    assert result["errors"] == {"paths": "path_not_found"}


async def test_full(hass, tmp_path, hass_ws_client, hass_client_no_auth):
    assert await async_setup_component(hass, "http", {})
    touch(tmp_path / "Inception (2010)" / "Inception (2010).mkv")
    Image.new("RGB", (1000, 1500), "red").save(tmp_path / "Inception (2010)" / "poster.jpg")
    touch(tmp_path / "Avatar.avi")
    events = async_capture_events(hass, EVENT_NEW_MEDIA)

    result = await _create(hass, tmp_path)
    assert result["type"] == "create_entry"
    entry = result["result"]

    # Premier scan : l'existant est compté mais pas annoncé.
    assert hass.states.get("sensor.films_titles").state == "2"
    assert events == []

    # Doublon refusé.
    again = await _create(hass, tmp_path)
    assert again["type"] == "abort"

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "jakeo/subscribe"})
    assert (await ws.receive_json())["success"]
    payload = (await ws.receive_json())["event"]
    items = {i["title"]: i for i in payload["libraries"][0]["items"]}
    assert set(items) == {"Inception", "Avatar"}
    assert items["Avatar"]["poster"] is None

    # Affiche : servie réduite, refusée avec un mauvais jeton.
    client = await hass_client_no_auth()
    resp = await client.get(items["Inception"]["poster"])
    assert resp.status == 200
    body = await resp.read()
    assert len(body) < 20000 and body[:2] == b"\xff\xd8"
    bad = items["Inception"]["poster"].replace(entry.data["token"], "x" * 32)
    assert (await client.get(bad)).status == 404

    # Nouveau film : détecté au scan suivant.
    touch(tmp_path / "Dune.2021.1080p.mkv")
    await _tick(hass)
    assert hass.states.get("sensor.films_titles").state == "3"
    assert hass.states.get("sensor.films_latest_addition").state == "Dune"
    assert len(events) == 1
    assert events[0].data["title"] == "Dune"
    assert events[0].data["type"] == "film"
    pushed = (await ws.receive_json())["event"]
    assert pushed["libraries"][0]["items"][0]["title"] == "Dune"

    # Scan suivant sans changement : rien de nouveau.
    await _tick(hass)
    assert len(events) == 1

    # Bouton de scan manuel.
    touch(tmp_path / "Alien (1979).mkv")
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.films_scan_now"}, blocking=True
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [e.data["title"] for e in events] == ["Dune", "Alien"]

    # Rechargement (comme un redémarrage) : pas de nouvelle annonce.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.films_titles").state == "4"
    assert len(events) == 2


async def test_nas_offline(hass, tmp_path):
    lib = tmp_path / "lib"
    touch(lib / "A.mkv")
    touch(lib / "B.mkv")
    events = async_capture_events(hass, EVENT_NEW_MEDIA)
    await _create(hass, lib)

    # Partage démonté : dossier vide, puis retour. Rien ne doit être annoncé.
    (lib / "A.mkv").rename(tmp_path / "A.mkv")
    (lib / "B.mkv").rename(tmp_path / "B.mkv")
    await _tick(hass)
    assert hass.states.get("sensor.films_titles").state == "0"
    (tmp_path / "A.mkv").rename(lib / "A.mkv")
    (tmp_path / "B.mkv").rename(lib / "B.mkv")
    await _tick(hass)
    assert hass.states.get("sensor.films_titles").state == "2"
    assert events == []

    # Dossier disparu : capteurs indisponibles.
    lib.rename(tmp_path / "moved")
    await _tick(hass)
    assert hass.states.get("sensor.films_titles").state == "unavailable"


async def test_series(hass, tmp_path):
    touch(tmp_path / "Dark" / "S01E01.mkv")
    events = async_capture_events(hass, EVENT_NEW_MEDIA)
    await _create(hass, tmp_path, kind="series")
    touch(tmp_path / "Dark" / "S01E02.mkv")
    await _tick(hass)
    assert [(e.data["type"], e.data["episodes"]) for e in events] == [("episode", 2)]


async def test_several_folders_and_options(hass, tmp_path):
    a, b, c = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    touch(a / "A.mkv")
    touch(b / "B1.mkv")
    touch(b / "B2.mkv")
    touch(c / "C.mkv")
    events = async_capture_events(hass, EVENT_NEW_MEDIA)
    result = await _create(hass, a, b)
    entry = result["result"]
    assert hass.states.get("sensor.films_titles").state == "3"

    # Un des deux partages se vide puis revient : aucune fausse annonce.
    (b / "B1.mkv").rename(tmp_path / "B1.mkv")
    (b / "B2.mkv").rename(tmp_path / "B2.mkv")
    await _tick(hass)
    assert hass.states.get("sensor.films_titles").state == "1"
    (tmp_path / "B1.mkv").rename(b / "B1.mkv")
    (tmp_path / "B2.mkv").rename(b / "B2.mkv")
    await _tick(hass)
    assert events == []

    # Ajout d'un dossier par les options.
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    done = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"paths": [str(a), str(b), str(c)], "scan_interval": 10, "plex_posters": True}
    )
    assert done["type"] == "create_entry"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.films_titles").state == "4"
    assert events == []  # le contenu existant du nouveau dossier n'est pas annoncé
    touch(c / "C2.mkv")
    await _tick(hass, 11)
    assert [e.data["title"] for e in events] == ["C2"]

    # Sans dossier : refusé.
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    bad = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"paths": [], "scan_interval": 10, "plex_posters": True}
    )
    assert bad["errors"] == {"paths": "no_path"}


PLEX = "http://plex.local:32400"


def _mock_plex(aioclient_mock, movies, episodes=(), shows=()):
    aioclient_mock.get(
        f"{PLEX}/library/sections",
        json={"MediaContainer": {"Directory": [
            {"key": "1", "type": "movie"}, {"key": "2", "type": "show"}, {"key": "3", "type": "artist"},
        ]}},
    )
    aioclient_mock.get(f"{PLEX}/library/sections/1/all?type=1", json={"MediaContainer": {"Metadata": movies}})
    aioclient_mock.get(f"{PLEX}/library/sections/2/all?type=2", json={"MediaContainer": {"Metadata": list(shows)}})
    aioclient_mock.get(f"{PLEX}/library/sections/2/all?type=4", json={"MediaContainer": {"Metadata": list(episodes)}})
    aioclient_mock.get(f"{PLEX}/photo/:/transcode", content=b"\xff\xd8plex-image")
    aioclient_mock.get(f"{PLEX}/identity", json={"MediaContainer": {"machineIdentifier": "abc123def456"}})


def _plex_entry(hass):
    MockConfigEntry(
        domain="plex", data={"server_config": {"url": PLEX, "token": "secret"}}
    ).add_to_hass(hass)


async def test_plex_posters(hass, tmp_path, hass_ws_client, hass_client_no_auth, aioclient_mock):
    assert await async_setup_component(hass, "http", {})
    _plex_entry(hass)
    touch(tmp_path / "Dune.2021.1080p" / "Dune.2021.1080p.mkv")  # trouvé par nom de fichier
    touch(tmp_path / "Astérix & Obélix (2023).mkv")  # trouvé par titre + année
    touch(tmp_path / "Inconnu.mkv")  # absent de Plex
    touch(tmp_path / "Local.mkv")
    Image.new("RGB", (100, 150), "red").save(tmp_path / "Local.jpg")  # image locale prioritaire
    _mock_plex(aioclient_mock, [
        {"ratingKey": "101", "summary": "Sur Arrakis…", "duration": 9300000, "audienceRating": 8.34,
         "contentRating": "Tous publics", "Genre": [{"tag": "Science-fiction"}], "viewCount": 2,
         "originallyAvailableAt": "2021-09-15",
         "title": "Dune : première partie", "year": 2021, "thumb": "/library/metadata/1/thumb/11",
         "Media": [{"Part": [{"file": "/data/films/Dune.2021.1080p/Dune.2021.1080p.mkv"}]}]},
        {"ratingKey": "102", "title": "Asterix & Obelix", "year": 2023, "thumb": "/library/metadata/2/thumb/22",
         "Media": [{"Part": [{"file": "/data/films/autre.mkv"}]}]},
        {"ratingKey": "103", "title": "Local", "year": None, "thumb": "/library/metadata/3/thumb/33", "Media": []},
        {"ratingKey": "104", "title": "Sans affiche", "Media": []},
    ])
    entry = (await _create(hass, tmp_path))["result"]

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "jakeo/subscribe"})
    await ws.receive_json()
    items = {i["title"]: i for i in (await ws.receive_json())["event"]["libraries"][0]["items"]}
    assert items["Inconnu"]["poster"] is None
    assert items["Dune"]["poster"] and items["Astérix & Obélix"]["poster"]

    assert items["Dune"]["watched"] is True and items["Astérix & Obélix"]["watched"] is False
    # Date de sortie : celle de Plex, sinon l'année du nom de fichier, sinon rien.
    assert items["Dune"]["released"] == "2021-09-15"
    assert items["Astérix & Obélix"]["released"] == "2023" and items["Inconnu"]["released"] is None
    assert "watched" not in items["Inconnu"]
    await ws.send_json({"id": 2, "type": "jakeo/details", "entry_id": entry.entry_id, "item_id": items["Dune"]["id"]})
    detail = (await ws.receive_json())["result"]
    assert (detail["plex_key"], detail["minutes"], detail["rating"], detail["genres"], detail["summary"]) == (
        "101", 155, 8.3, ["Science-fiction"], "Sur Arrakis…")
    await ws.send_json({"id": 3, "type": "jakeo/details", "entry_id": entry.entry_id, "item_id": "nope"})
    assert (await ws.receive_json())["success"] is False

    client = await hass_client_no_auth()
    calls = len(aioclient_mock.mock_calls)
    resp = await client.get(items["Dune"]["poster"])
    assert resp.status == 200 and await resp.read() == b"\xff\xd8plex-image"
    method, url, _, headers = aioclient_mock.mock_calls[-1]
    assert url.query["url"] == "/library/metadata/1/thumb/11"
    assert headers["X-Plex-Token"] == "secret"
    # Deuxième demande : servie depuis le disque, sans rappeler Plex.
    assert (await client.get(items["Dune"]["poster"])).status == 200
    assert len(aioclient_mock.mock_calls) == calls + 1
    # L'image locale ne passe pas par Plex.
    local = await client.get(items["Local"]["poster"])
    assert (await local.read())[:2] == b"\xff\xd8" and len(aioclient_mock.mock_calls) == calls + 1

    # Plex arrêté après un rechargement : les affiches déjà connues restent.
    aioclient_mock.clear_requests()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = hass.config_entries.async_get_entry(entry.entry_id).runtime_data
    dune = next(i for i in coordinator.data if i.title == "Dune")
    assert coordinator.poster_url(dune) == items["Dune"]["poster"].split("?")[0] + "?" + items["Dune"]["poster"].split("?")[1]
    assert (await client.get(coordinator.poster_url(dune))).status == 200

    # Option désactivée : plus d'affiches Plex.
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {"paths": [str(tmp_path)], "scan_interval": 5, "plex_posters": False}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = hass.config_entries.async_get_entry(entry.entry_id).runtime_data
    dune = next(i for i in coordinator.data if i.title == "Dune")
    assert coordinator.poster_url(dune) is None


async def test_plex_series_and_failure(hass, tmp_path, aioclient_mock):
    _plex_entry(hass)
    touch(tmp_path / "Dark" / "Saison 1" / "Dark.S01E01.mkv")
    touch(tmp_path / "Loki - Saison 1" / "e1.mkv")
    _mock_plex(aioclient_mock, [], shows=[
        {"ratingKey": "9", "title": "Dark", "thumb": "/library/metadata/9/thumb/1", "leafCount": 26, "viewedLeafCount": 26},
        {"ratingKey": "8", "title": "Loki (2021)", "thumb": "/library/metadata/8/thumb/1", "leafCount": 6, "viewedLeafCount": 2},
    ], episodes=[
        {"grandparentRatingKey": "9", "grandparentTitle": "Dark", "grandparentThumb": "/library/metadata/9/thumb/1",
         "Media": [{"Part": [{"file": "/media/Series/Dark/Saison 1/Dark.S01E01.mkv"}]}]},
        {"grandparentRatingKey": "8", "grandparentTitle": "Loki", "grandparentThumb": "/library/metadata/8/thumb/1",
         "Media": [{"Part": [{"file": "/media/Series/Loki - Saison 1/e1.mkv"}]}]},
    ])
    entry = (await _create(hass, tmp_path, kind="series"))["result"]
    coordinator = entry.runtime_data
    assert all(coordinator.poster_url(i) for i in coordinator.data) and len(coordinator.data) == 2
    flags = {i["title"]: i["watched"] for i in coordinator.as_dict()["items"]}
    assert flags == {"Dark": True, "Loki (2021)": False}


async def test_plex_down_does_not_break_scan(hass, tmp_path, aioclient_mock):
    _plex_entry(hass)
    touch(tmp_path / "A.mkv")
    aioclient_mock.get(f"{PLEX}/library/sections", status=500)
    await _create(hass, tmp_path)
    assert hass.states.get("sensor.films_titles").state == "1"


async def test_non_utf8_names(hass, tmp_path, hass_ws_client, aioclient_mock):
    """Noms de fichiers en Windows-1252 (« é » = 0xE9), comme sur un vieux NAS."""
    import os

    _plex_entry(hass)
    folder = os.fsencode(str(tmp_path))
    name = b"Irr\xe9ductible (2022).mkv"
    with open(os.path.join(folder, name), "wb") as handle:
        handle.write(b"x")
    body = (
        b'{"MediaContainer": {"Metadata": [{"ratingKey": "5", "title": "Autre", "thumb": "/library/metadata/5/thumb/1",'
        b' "Media": [{"Part": [{"file": "/data/' + name + b'"}]}]}]}}'
    )
    aioclient_mock.get(
        f"{PLEX}/library/sections",
        json={"MediaContainer": {"Directory": [{"key": "1", "type": "movie"}]}},
    )
    aioclient_mock.get(f"{PLEX}/library/sections/1/all?type=1", content=body)
    events = async_capture_events(hass, EVENT_NEW_MEDIA)
    await _create(hass, tmp_path)

    assert hass.states.get("sensor.films_latest_addition").state == "Irréductible"
    assert hass.states.get("sensor.films_latest_addition").attributes["fichier"].endswith("Irréductible (2022).mkv")
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "jakeo/subscribe"})
    await ws.receive_json()
    item = (await ws.receive_json())["event"]["libraries"][0]["items"][0]
    assert item["title"] == "Irréductible" and item["poster"]  # retrouvé dans Plex par nom de fichier

    with open(os.path.join(folder, b"\xc9t\xe9.mkv"), "wb") as handle:
        handle.write(b"x")
    await _tick(hass)
    assert events[0].data["title"] == "Été" and events[0].data["path"].endswith("Été.mkv")


async def test_exclude(hass, tmp_path):
    touch(tmp_path / "Dune" / "Dune.mkv")
    touch(tmp_path / "Audio Format Bumpers" / "DTS" / "dts.mkv")
    touch(tmp_path / "Ratings Bumpers" / "r.mkv")
    touch(tmp_path / "Trivia" / "t.mkv")
    touch(tmp_path / "bande-annonce.mkv")
    await _create(hass, tmp_path, exclude=["*bumpers", "TRIVIA", "bande-annonce"])
    assert hass.states.get("sensor.films_titles").state == "1"


async def test_old_store_and_new_film_poster(hass, tmp_path, hass_storage, aioclient_mock):
    """Mémoire d'une version précédente (affiche seule), puis nouveau film déjà connu de Plex."""
    _plex_entry(hass)
    touch(tmp_path / "A.mkv")
    _mock_plex(aioclient_mock, [
        {"ratingKey": "1", "title": "A", "thumb": "/t/a", "Media": []},
        {"ratingKey": "2", "title": "B", "thumb": "/t/b", "Media": []},
    ])
    events = async_capture_events(hass, EVENT_NEW_MEDIA)
    entry = (await _create(hass, tmp_path))["result"]
    key = f"jakeo.{entry.entry_id}"
    await hass.config_entries.async_unload(entry.entry_id)
    stored = hass_storage[key]["data"]
    stored["plex"] = {item_id: meta["thumb"] for item_id, meta in stored["plex"].items()}
    aioclient_mock.clear_requests()
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    assert coordinator.poster_url(coordinator.data[0])  # Plex arrêté : l'affiche connue reste

    _mock_plex(aioclient_mock, [
        {"ratingKey": "1", "title": "A", "thumb": "/t/a", "Media": []},
        {"ratingKey": "2", "title": "B", "thumb": "/t/b", "Media": []},
    ])
    touch(tmp_path / "B.mkv")
    await _tick(hass)
    assert events[0].data["title"] == "B" and events[0].data["poster"]


async def test_series_split_in_several_folders(hass, tmp_path, aioclient_mock):
    """Un dossier par épisode : la carte ne montre la série qu'une fois."""
    _plex_entry(hass)
    episodes = []
    for n in (1, 2, 3):
        folder = f"His Dark Materials S01E0{n} FRENCH 1080p"
        touch(tmp_path / folder / f"e{n}.mkv")
        episodes.append({"grandparentRatingKey": "7", "Media": [{"Part": [{"file": f"/media/Series/{folder}/e{n}.mkv"}]}]})
    touch(tmp_path / "Dark" / "e1.mkv")
    _mock_plex(aioclient_mock, [], episodes=episodes, shows=[
        {"ratingKey": "7", "title": "His Dark Materials", "thumb": "/t/7", "leafCount": 8, "viewedLeafCount": 0},
    ])
    entry = (await _create(hass, tmp_path, kind="series"))["result"]
    items = {i["title"]: i["episodes"] for i in entry.runtime_data.as_dict()["items"]}
    assert items == {"His Dark Materials": 3, "Dark": 1}
    assert hass.states.get("sensor.films_titles").state == "4"  # les capteurs comptent les dossiers


async def test_resume_episodes_and_summary(hass, tmp_path, hass_ws_client, aioclient_mock):
    """Lecture commencée, liste des épisodes et résumé groupé des nouveautés."""
    from custom_components.jakeo.const import EVENT_SUMMARY, SUMMARY_DELAY

    _plex_entry(hass)
    films, series = tmp_path / "films", tmp_path / "series"
    touch(films / "Dune (2021).mkv")
    for n in (1, 2, 3):
        touch(series / "Nord" / f"S01E0{n}.mkv")

    def ep(n, **extra):
        return {"ratingKey": str(70 + n), "grandparentRatingKey": "7", "parentIndex": 1, "index": n,
                "title": f"Épisode {n}", "duration": 3000000,
                "Media": [{"Part": [{"file": f"/media/Series/Nord/S01E0{n}.mkv"}]}], **extra}

    _mock_plex(
        aioclient_mock,
        [{"ratingKey": "1", "title": "Dune", "year": 2021, "thumb": "/t/1", "duration": 6000000,
          "viewOffset": 1500000, "lastViewedAt": 50, "Media": [{"Part": [{"file": "/x/Dune (2021).mkv"}]}]}],
        episodes=[ep(3), ep(1, viewCount=1), ep(2, viewOffset=1800000, lastViewedAt=99)],
        shows=[{"ratingKey": "7", "title": "Nord", "thumb": "/t/7", "leafCount": 3, "viewedLeafCount": 1}],
    )
    film = (await _create(hass, films))["result"]
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Séries", "paths": [str(series)], "kind": "series", "scan_interval": 5},
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    show = result["result"]

    (dune,) = film.runtime_data.as_dict()["items"]
    assert (dune["progress"], dune["left"], dune["viewed"]) == (0.25, 75, 50)
    (nord,) = show.runtime_data.as_dict()["items"]
    assert nord["unseen"] == 2
    assert nord["resume"] == {"key": "72", "label": "S01E02", "progress": 0.6, "left": 20, "offset": 1800, "viewed": 99}

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "jakeo/details", "entry_id": show.entry_id, "item_id": nord["id"]})
    detail = (await client.receive_json())["result"]
    assert [e["label"] for e in detail["episode_list"]] == ["S01E01", "S01E02", "S01E03"]
    assert [e["watched"] for e in detail["episode_list"]] == [True, False, False]
    assert detail["next"] == {"key": "73", "label": "S01E03"} and detail["resume"]["key"] == "72"

    # Deux films et un épisode arrivent : trois annonces, un seul résumé.
    singles = async_capture_events(hass, EVENT_NEW_MEDIA)
    summaries = async_capture_events(hass, EVENT_SUMMARY)
    touch(films / "Alien (1979).mkv")
    touch(films / "Heat (1995).mkv")
    touch(series / "Nord" / "S01E04.mkv")
    await _tick(hass)
    assert len(singles) == 3 and not summaries
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=SUMMARY_DELAY + 400))
    await hass.async_block_till_done()
    (summary,) = summaries
    assert summary.data["count"] == 3 and summary.data["title"] == "3 nouveautés sur le NAS"
    assert summary.data["message"].split("\n") == [
        "Films : Alien (1979), Heat (1995)", "Séries : Nord (1 nouvel épisode)",
    ]


async def test_refresh_button(hass, tmp_path, hass_ws_client, aioclient_mock):
    """« Actualiser » : Plex analyse, nos dossiers sont relus, puis les fiches Plex."""
    from custom_components.jakeo.const import PLEX_RESCAN

    _plex_entry(hass)
    touch(tmp_path / "Dune (2021).mkv")
    movies = []
    _mock_plex(aioclient_mock, movies)
    aioclient_mock.get(f"{PLEX}/library/sections/all/refresh", text="")
    entry = (await _create(hass, tmp_path))["result"]
    assert entry.runtime_data.as_dict()["plex"] == 0

    touch(tmp_path / "Alien (1979).mkv")
    movies.append({"ratingKey": "1", "title": "Dune", "year": 2021, "thumb": "/t/1"})
    aioclient_mock.clear_requests()
    _mock_plex(aioclient_mock, movies)
    aioclient_mock.get(f"{PLEX}/library/sections/all/refresh", text="")
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "jakeo/refresh"})
    assert (await client.receive_json())["result"] == {"plex": True, "wait": PLEX_RESCAN}
    assert any(str(call[1]).endswith("/library/sections/all/refresh") for call in aioclient_mock.mock_calls)
    assert hass.states.get("sensor.films_titles").state == "2"  # dossiers relus tout de suite

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=PLEX_RESCAN + 5))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.as_dict()["plex"] == 1  # fiche Plex relue après l'analyse


async def test_play_on_tv(hass, tmp_path, hass_ws_client, aioclient_mock):
    """« Lire » envoie à l'appareil le lien que l'appli Plex comprend."""
    from pytest_homeassistant_custom_component.common import async_mock_service

    _plex_entry(hass)
    touch(tmp_path / "Dune (2021).mkv")
    _mock_plex(aioclient_mock, [{"ratingKey": "1", "title": "Dune", "year": 2021}])
    await _create(hass, tmp_path)
    calls = async_mock_service(hass, "androidtv", "adb_command")
    client = await hass_ws_client(hass)

    await client.send_json({"id": 1, "type": "jakeo/subscribe"})
    await client.receive_json()
    assert (await client.receive_json())["event"]["plex_server"] == "abc123def456"

    await client.send_json({"id": 2, "type": "jakeo/play", "entity_id": "media_player.tv", "key": "42"})
    assert (await client.receive_json())["success"]
    assert calls[0].data == {
        "entity_id": "media_player.tv",
        "command": "am start -a android.intent.action.VIEW -p com.plexapp.android -d "
        "'plex://watch/video?uri=server%3A%2F%2Fabc123def456%2Fcom.plexapp.plugins.library%2Flibrary%2Fmetadata%2F42'",
    }
    await client.send_json({"id": 3, "type": "jakeo/play", "entity_id": "media_player.tv", "key": "7", "action": "details_tv"})
    assert (await client.receive_json())["result"]["uri"] == "plex://libraries/abc123def456/unmatched/tv/%2Flibrary%2Fmetadata%2F7"
    # Une clé qui n'est pas un nombre ne part jamais vers l'appareil.
    await client.send_json({"id": 4, "type": "jakeo/play", "entity_id": "media_player.tv", "key": "1'; reboot; '"})
    assert not (await client.receive_json())["success"] and len(calls) == 2
    # Reprise : la position part avec le lien, en secondes.
    await client.send_json({"id": 5, "type": "jakeo/play", "entity_id": "media_player.tv", "key": "42", "offset": 2838})
    assert (await client.receive_json())["result"]["uri"].endswith("%2Flibrary%2Fmetadata%2F42&offset=2838")
    await client.send_json({"id": 6, "type": "jakeo/play", "entity_id": "media_player.tv", "key": "42", "offset": "1; reboot"})
    assert (await client.receive_json())["success"] is False
    # La position du moment est redemandée à Plex : elle l'emporte sur celle de la carte.
    aioclient_mock.get(f"{PLEX}/library/metadata/43", json={"MediaContainer": {"Metadata": [{"viewOffset": 3000999}]}})
    await client.send_json({"id": 7, "type": "jakeo/play", "entity_id": "media_player.tv", "key": "43", "offset": 2838})
    assert (await client.receive_json())["result"]["uri"].endswith("%2Fmetadata%2F43&offset=3000")
    # Plex ne connaît plus de position (titre terminé depuis) : la lecture part du début.
    aioclient_mock.get(f"{PLEX}/library/metadata/44", json={"MediaContainer": {"Metadata": [{"ratingKey": "44"}]}})
    await client.send_json({"id": 8, "type": "jakeo/play", "entity_id": "media_player.tv", "key": "44", "offset": 2838})
    assert (await client.receive_json())["result"]["uri"].endswith("%2Fmetadata%2F44")


async def test_reprise_from_former_domain(hass, tmp_path, hass_storage):
    """Une bibliothèque de l'ancien domaine est recréée avec son historique."""
    import os
    import shutil

    from custom_components.jakeo.scanner import scan_library

    touch(tmp_path / "Avatar.avi")
    [item] = scan_library([str(tmp_path)], "films", [])
    old = MockConfigEntry(
        domain="bibliotheque", title="Films", unique_id=str(tmp_path),
        data={"kind": "films", "token": "jeton"},
        options={"paths": [str(tmp_path)], "scan_interval": 7, "plex_posters": False, "exclude": ["Trivia"]},
    )
    old.add_to_hass(hass)
    hass_storage[f"bibliotheque.{old.entry_id}"] = {
        "version": 1, "key": f"bibliotheque.{old.entry_id}",
        "data": {"known": {item.id: {"n": 1, "seen": 1234.0, "root": str(tmp_path)}}, "roots": [str(tmp_path)]},
    }
    posters = hass.config.path(".bibliotheque_affiches", old.entry_id)
    touch(__import__("pathlib").Path(posters) / "avatar-abc.jpg")
    events = async_capture_events(hass, EVENT_NEW_MEDIA)
    try:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        await hass.async_block_till_done(wait_background_tasks=True)
        assert result["type"] == "abort" and result["reason"] == "reprise_done"

        assert hass.config_entries.async_entries("bibliotheque") == []
        [entry] = hass.config_entries.async_entries(DOMAIN)
        assert entry.title == "Films"
        assert entry.data["token"] == "jeton" and entry.data["reprise"] == old.entry_id
        assert entry.options == {"paths": [str(tmp_path)], "scan_interval": 7, "plex_posters": False, "exclude": ["Trivia"]}
        assert hass.states.get("sensor.films_titles").state == "1"
        assert events == []  # rien n'est annoncé comme nouveau

        # L'historique suit : les dates d'ajout d'origine et les affiches déjà téléchargées.
        kept = hass_storage[f"jakeo.{entry.entry_id}"]["data"]["known"]
        assert kept[item.id]["seen"] == 1234.0
        assert entry.runtime_data.added(item) == 1234.0
        assert f"jakeo.reprise.{old.entry_id}" not in hass_storage
        assert os.path.isfile(hass.config.path(".jakeo_affiches", entry.entry_id, "avatar-abc.jpg"))
        assert not os.path.exists(hass.config.path(".jakeo_affiches", f"reprise-{old.entry_id}"))

        assert "jakeo.reprise" not in hass_storage
        # Une fois la reprise faite, on ajoute une bibliothèque comme d'habitude.
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        assert result["type"] == "form"
    finally:
        shutil.rmtree(hass.config.path(".bibliotheque_affiches"), ignore_errors=True)
        shutil.rmtree(hass.config.path(".jakeo_affiches"), ignore_errors=True)


async def test_reprise_after_former_integration_removed(hass, tmp_path, hass_storage):
    """L'ancienne intégration a mis ses bibliothèques de côté, puis a été désinstallée."""
    from custom_components.jakeo.scanner import scan_library

    touch(tmp_path / "Avatar.avi")
    [item] = scan_library([str(tmp_path)], "films", [])
    hass_storage["jakeo.reprise"] = {
        "version": 1, "key": "jakeo.reprise",
        "data": {"entries": [{
            "old_id": "ANCIEN", "title": "Dessins animés", "unique_id": str(tmp_path),
            "data": {"kind": "films", "token": "jeton"},
            "options": {"paths": [str(tmp_path)], "scan_interval": 5},
        }]},
    }
    hass_storage["jakeo.reprise.ANCIEN"] = {
        "version": 1, "key": "jakeo.reprise.ANCIEN",
        "data": {"known": {item.id: {"n": 1, "seen": 4321.0, "root": str(tmp_path)}}, "roots": [str(tmp_path)]},
    }
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] == "abort" and result["reason"] == "reprise_done"
    assert result["description_placeholders"] == {"names": "Dessins animés"}

    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert entry.title == "Dessins animés" and entry.data["token"] == "jeton"
    assert entry.runtime_data.added(item) == 4321.0
    assert "jakeo.reprise" not in hass_storage and "jakeo.reprise.ANCIEN" not in hass_storage
    assert hass.states.get("sensor.dessins_animes_titles").state == "1"


YT_FEED = "https://www.youtube.com/feeds/videos.xml"


def _yt_feed(name, videos):
    entries = "".join(
        f"""<entry><yt:videoId>{vid}</yt:videoId><title>{title}</title>
        <link rel="alternate" href="https://www.youtube.com/{'shorts/' if short else 'watch?v='}{vid}"/>
        <published>{published}</published>
        <media:group><media:community><media:statistics views="{views}"/></media:community></media:group>
        </entry>"""
        for vid, title, published, views, short in videos
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?><feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
        'xmlns:media="http://search.yahoo.com/mrss/" xmlns="http://www.w3.org/2005/Atom">'
        f"<author><name>{name}</name></author>{entries}</feed>"
    )


async def test_youtube_feed(hass, tmp_path, hass_ws_client, aioclient_mock):
    """Les vidéos des chaînes suivies, toutes chaînes réunies, de la plus récente à la plus ancienne."""
    from homeassistant.config_entries import ConfigEntryState, ConfigSubentryData
    from homeassistant.helpers import entity_registry as er
    from pytest_homeassistant_custom_component.common import async_mock_service

    one, two = "UC" + "a" * 22, "UC" + "b" * 22
    account = MockConfigEntry(
        domain="youtube",
        title="Compte un",
        state=ConfigEntryState.LOADED,
        subentries_data=[
            ConfigSubentryData(data={}, subentry_type="channel", title="Chaîne A", unique_id=one),
            ConfigSubentryData(data={}, subentry_type="channel", title="Chaîne B", unique_id=two),
        ],
    )
    account.add_to_hass(hass)
    from homeassistant.config_entries import ConfigEntryDisabler

    # Un compte désactivé est ignoré ; un compte qui n'a pas démarré garde ses chaînes.
    MockConfigEntry(
        domain="youtube", title="Désactivé", disabled_by=ConfigEntryDisabler.USER,
        subentries_data=[ConfigSubentryData(data={}, subentry_type="channel", title="Cachée", unique_id="UC" + "z" * 22)],
    ).add_to_hass(hass)
    stuck = MockConfigEntry(
        domain="youtube", title="En erreur", state=ConfigEntryState.SETUP_ERROR,
        subentries_data=[ConfigSubentryData(data={}, subentry_type="channel", title="Chaîne B", unique_id=two)],
    )
    stuck.add_to_hass(hass)
    sensor = er.async_get(hass).async_get_or_create(
        "sensor", "youtube", f"{account.entry_id}_{one}_subscribers"
    )
    hass.states.async_set(sensor.entity_id, "10", {"entity_picture": "https://img.example/a.jpg"})

    # Chaîne A : le flux « vidéos » répond. Chaîne B : il manque, le flux complet sert de secours.
    aioclient_mock.get(
        f"{YT_FEED}?playlist_id=UULF{'a' * 22}",
        text=_yt_feed("Chaîne A", [
            ("aaaaaaaaaa1", "Ancienne", "2026-12-20T10:00:00+00:00", 5, False),
            ("aaaaaaaaaa2", "Récente", "2026-12-27T18:00:00+00:00", 7, False),
        ]),
    )
    aioclient_mock.get(f"{YT_FEED}?playlist_id=UULF{'b' * 22}", status=404)
    aioclient_mock.get(
        f"{YT_FEED}?channel_id={two}",
        text=_yt_feed("Chaîne B", [
            ("bbbbbbbbbb1", "Du milieu", "2026-12-25T09:00:00+00:00", 3, False),
            ("bbbbbbbbbb2", "Courte", "2026-12-27T20:00:00+00:00", 9, True),
        ]),
    )
    touch(tmp_path / "Dune (2021).mkv")
    await _create(hass, tmp_path)
    client = await hass_ws_client(hass)

    await client.send_json({"id": 1, "type": "jakeo/youtube"})
    result = (await client.receive_json())["result"]
    assert [video["title"] for video in result["videos"]] == ["Récente", "Du milieu", "Ancienne"]
    assert result["videos"][0] == {
        "id": "aaaaaaaaaa2", "title": "Récente", "channel": one,
        "published": "2026-12-27T18:00:00+00:00", "views": 7,
    }
    assert result["accounts"] == [{
        "id": account.entry_id, "title": "Compte un",
        "channels": [
            {"id": one, "title": "Chaîne A", "picture": "https://img.example/a.jpg"},
            {"id": two, "title": "Chaîne B", "picture": None},
        ],
    }, {
        "id": stuck.entry_id, "title": "En erreur",
        "channels": [{"id": two, "title": "Chaîne B", "picture": None}],
    }]
    assert result["failed"] == 0

    # Les flux ne sont pas relus à chaque appel.
    before = aioclient_mock.call_count
    await client.send_json({"id": 2, "type": "jakeo/youtube", "refresh": True})
    assert len((await client.receive_json())["result"]["videos"]) == 3
    assert aioclient_mock.call_count == before

    calls = async_mock_service(hass, "androidtv", "adb_command")
    await client.send_json({"id": 3, "type": "jakeo/youtube_play", "entity_id": "media_player.tv", "video_id": "aaaaaaaaaa2"})
    assert (await client.receive_json())["success"]
    assert calls[0].data == {
        "entity_id": "media_player.tv",
        "command": "am start -a android.intent.action.VIEW -p com.amazon.firetv.youtube "
        "-d 'https://www.youtube.com/watch?v=aaaaaaaaaa2'",
    }
    for bad in (
        {"video_id": "x'; reboot #"},
        {"video_id": "aaaaaaaaaa2", "app": "com.x; reboot"},
    ):
        await client.send_json({"id": 4 + len(bad), "type": "jakeo/youtube_play", "entity_id": "media_player.tv", **bad})
        assert (await client.receive_json())["success"] is False
    assert len(calls) == 1
    account.mock_state(hass, ConfigEntryState.NOT_LOADED)  # rien à décharger en fin de test
    stuck.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_youtube_feed_failure(hass, tmp_path, hass_ws_client, aioclient_mock):
    """Un flux illisible n'empêche pas les autres ; un document douteux est refusé."""
    from homeassistant.config_entries import ConfigEntryState, ConfigSubentryData

    from custom_components.jakeo.youtube import parse_feed
    import pytest

    with pytest.raises(ValueError):
        parse_feed('<!DOCTYPE x [<!ENTITY a "b">]><feed/>', "UC" + "a" * 22)

    one, two = "UC" + "c" * 22, "UC" + "d" * 22
    account = MockConfigEntry(
        domain="youtube", title="Compte", state=ConfigEntryState.LOADED,
        subentries_data=[
            ConfigSubentryData(data={}, subentry_type="channel", title="Muette", unique_id=one),
            ConfigSubentryData(data={}, subentry_type="channel", title="Bavarde", unique_id=two),
        ],
    )
    account.add_to_hass(hass)
    aioclient_mock.get(f"{YT_FEED}?playlist_id=UULF{'c' * 22}", status=500)
    aioclient_mock.get(f"{YT_FEED}?channel_id={one}", text="ceci n'est pas un flux")
    aioclient_mock.get(
        f"{YT_FEED}?playlist_id=UULF{'d' * 22}",
        text=_yt_feed("Bavarde", [("dddddddddd1", "Seule", "2026-12-26T09:00:00+00:00", 1, False)]),
    )
    touch(tmp_path / "Dune (2021).mkv")
    await _create(hass, tmp_path)
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "jakeo/youtube"})
    result = (await client.receive_json())["result"]
    assert [video["title"] for video in result["videos"]] == ["Seule"]
    assert result["failed"] == 1
    account.mock_state(hass, ConfigEntryState.NOT_LOADED)


# Relevé réel d'une Fire TV : chaque session y figure deux fois, YouTube est en lecture.
SESSIONS = """  package=com.spotify.tv.android
  active=false
  state=PlaybackState {state=0, position=33450, buffered position=0, speed=1.0, updated=511302471, actions=2368383, custom actions=[], active item id=-1, error=null}
  metadata:size=12, description=The Mail Delivery Song, Thomas & Friends, All Engines Go
  package=com.amazon.firetv.youtube
  active=true
  state=PlaybackState {state=3, position=945766, buffered position=0, speed=1.0, updated=512145779, actions=383, custom actions=[], active item id=-1, error=null}
  metadata:size=4, description=Récente, avec une virgule, Chaîne A, null
Sessions Stack - have 2 sessions:
    package=com.amazon.firetv.youtube
    active=true
    state=PlaybackState {state=3, position=945766, buffered position=0, speed=1.0, updated=512145779, actions=383, custom actions=[], active item id=-1, error=null}
    metadata:size=4, description=Récente, avec une virgule, Chaîne A, null
UPTIME
512630.94 1694663.05
"""


def test_parse_sessions():
    from custom_components.jakeo.now import parse_sessions

    assert parse_sessions(SESSIONS, "com.amazon.firetv.youtube") == {
        "app": "com.amazon.firetv.youtube",
        "title": "Récente, avec une virgule",
        "artist": "Chaîne A",
        "state": "playing",
        "position": 1431,  # 945,8 s au dernier changement, plus 485,2 s écoulées depuis
    }
    paused = SESSIONS.replace("state=3", "state=2")
    assert parse_sessions(paused)["state"] == "paused"
    assert parse_sessions(paused)["position"] == 946  # en pause, la position ne court pas
    assert parse_sessions(SESSIONS.replace("active=true", "active=false")) is None
    assert parse_sessions("") is None
    # Réponse telle que la commande la renvoie : lignes raccourcies, sans retrait.
    short = (
        "package=com.amazon.firetv.youtube\nactive=true\n"
        "state=PlaybackState {state=3, position=1583508, buffered position=0, speed=1.0, updated=512847465\n"
        'metadata:size=4, description=CE QUE VOUS N\'AVEZ PAS VU DANS "1 ÉTOILE" (En Allemagne), Lil Joyca, null\n'
        "UPTIME\n513147.06 1696041.77\n"
    )
    found = parse_sessions(short)
    assert found["title"] == 'CE QUE VOUS N\'AVEZ PAS VU DANS "1 ÉTOILE" (En Allemagne)'
    assert found["artist"] == "Lil Joyca" and found["position"] == 1883
    assert parse_sessions("n'importe quoi\nUPTIME\npas un nombre") is None


async def test_now_playing(hass, tmp_path, hass_ws_client, aioclient_mock):
    """La carte reçoit ce que joue la télé ; une vidéo quittée après un moment devient « vue »."""
    from homeassistant.config_entries import ConfigEntryState, ConfigSubentryData
    from homeassistant.helpers import entity_registry as er

    from custom_components.jakeo.now import watcher

    one = "UC" + "a" * 22
    account = MockConfigEntry(
        domain="youtube", title="Compte", state=ConfigEntryState.LOADED,
        subentries_data=[ConfigSubentryData(data={}, subentry_type="channel", title="Chaîne A", unique_id=one)],
    )
    account.add_to_hass(hass)
    aioclient_mock.get(
        f"{YT_FEED}?playlist_id=UULF{'a' * 22}",
        text=_yt_feed("Chaîne A", [
            ("aaaaaaaaaa1", "Récente, avec une virgule", "2026-12-27T18:00:00+00:00", 7, False),
            ("aaaaaaaaaa2", "Autre", "2026-12-26T18:00:00+00:00", 7, False),
        ]),
    )
    registry = er.async_get(hass)
    tv = registry.async_get_or_create("media_player", "androidtv", "tv").entity_id
    other = registry.async_get_or_create("media_player", "cast", "x").entity_id
    answer = {"text": SESSIONS, "calls": 0}

    async def _adb(call):
        answer["calls"] += 1
        hass.states.async_set(tv, "playing", {"app_id": "com.amazon.firetv.youtube", "adb_response": answer["text"]})

    hass.services.async_register("androidtv", "adb_command", _adb)
    hass.states.async_set(tv, "playing", {"app_id": "com.amazon.firetv.youtube"})
    touch(tmp_path / "Dune (2021).mkv")
    touch(tmp_path / "Dune (2021).jpg")
    await _create(hass, tmp_path)
    client = await hass_ws_client(hass)

    await client.send_json({"id": 1, "type": "jakeo/youtube"})
    assert (await client.receive_json())["result"]["seen"] == []

    # Un appareil d'une autre intégration est refusé : aucune commande ne lui est envoyée.
    await client.send_json({"id": 2, "type": "jakeo/now", "entity_id": other})
    assert (await client.receive_json())["error"]["code"] == "not_supported"

    await client.send_json({"id": 3, "type": "jakeo/now", "entity_id": tv})
    assert (await client.receive_json())["success"]
    assert (await client.receive_json())["event"]["now"] is None  # avant la première lecture
    event = (await client.receive_json())["event"]
    assert event["now"]["title"] == "Récente, avec une virgule"
    assert event["now"]["position"] == 1431 and event["seen_changes"] == 0
    assert event["picture"] == "https://i.ytimg.com/vi/aaaaaaaaaa1/mqdefault.jpg"
    assert answer["calls"] == 1

    # La télé passe à autre chose : la vidéo, lue plus de trois minutes, est marquée vue.
    answer["text"] = SESSIONS.replace("Récente, avec une virgule", "Autre").replace("position=945766", "position=1000").replace("512630.94", "512146.00")
    watch = watcher(hass)
    watch._read.clear()
    await watch.async_read(tv)
    event = (await client.receive_json())["event"]
    assert event["now"]["title"] == "Autre" and event["seen_changes"] == 1
    await client.send_json({"id": 4, "type": "jakeo/youtube"})
    assert (await client.receive_json())["result"]["seen"] == ["aaaaaaaaaa1"]

    # « Autre » n'a joué que quelques secondes : quittée, elle ne devient pas « vue ».
    hass.states.async_set(tv, "off", {})
    watch._read.clear()
    await watch.async_read(tv)
    event = (await client.receive_json())["event"]
    assert event["now"] is None and event["picture"] is None
    assert answer["calls"] == 2  # appareil éteint : aucune commande envoyée

    # Un film de la bibliothèque : la barre reçoit son affiche.
    from custom_components.jakeo import api

    film = {"app": "com.plexapp.android", "title": "dune", "artist": None}
    coordinator = api._coordinators(hass)[0]
    expected = coordinator.as_dict()["items"][0]["poster"]
    assert expected and await api._now_picture(hass, film) == expected
    assert await api._now_picture(hass, {**film, "title": "Inconnu"}) is None

    # Vidéo hors du fil : cherchée une seule fois avec le compte de l'intégration YouTube.
    from custom_components.jakeo.youtube import SEARCH_URL

    hass.config_entries.async_update_entry(account, data={"token": {"access_token": "jeton"}})
    aioclient_mock.get(SEARCH_URL, json={"items": [
        {"id": {"videoId": "zzzzzzzzzz1"}, "snippet": {"channelTitle": "Une autre"}},
        {"id": {"videoId": "zzzzzzzzzz2"}, "snippet": {"channelTitle": "Chaîne B"}},
    ]})
    old = {"app": "com.amazon.firetv.youtube", "title": "Ancienne", "artist": "Chaîne B"}
    calls = aioclient_mock.call_count
    assert await api._now_picture(hass, old) == "https://i.ytimg.com/vi/zzzzzzzzzz2/mqdefault.jpg"
    assert await api._now_picture(hass, old) == "https://i.ytimg.com/vi/zzzzzzzzzz2/mqdefault.jpg"
    assert aioclient_mock.call_count == calls + 1
    assert aioclient_mock.mock_calls[-1][3]["Authorization"] == "Bearer jeton"
    # Introuvable, mais d'une chaîne suivie : l'image de la chaîne.
    registry.async_get_or_create(
        "sensor", "youtube", f"{account.entry_id}_{one}_subscribers", config_entry=account
    )
    sensor = registry.async_get_entity_id("sensor", "youtube", f"{account.entry_id}_{one}_subscribers")
    hass.states.async_set(sensor, "1", {"entity_picture": "https://yt3.example/a.jpg"})
    lost = {"app": "com.amazon.firetv.youtube", "title": "Perdue", "artist": "Chaîne A"}
    assert await api._now_picture(hass, lost) == "https://yt3.example/a.jpg"

    # Sans carte ouverte ni vidéo suivie, l'appareil n'est plus relu.
    hass.states.async_set(tv, "playing", {"app_id": "com.amazon.firetv.youtube"})
    assert watch.cards[tv] == 1
    await client.send_json({"id": 8, "type": "unsubscribe_events", "subscription": 3})
    assert (await client.receive_json())["success"]
    assert watch.cards[tv] == 0
    watch._read.clear()
    await watch._tick(None)
    assert answer["calls"] == 2

    # Marquage à la main, dans un sens puis dans l'autre.
    await client.send_json({"id": 9, "type": "jakeo/youtube_seen", "video_id": "aaaaaaaaaa2", "seen": True})
    assert (await client.receive_json())["result"] == {"changed": True}
    await client.send_json({"id": 10, "type": "jakeo/youtube_seen", "video_id": "aaaaaaaaaa1", "seen": False})
    assert (await client.receive_json())["result"] == {"changed": True}
    await client.send_json({"id": 11, "type": "jakeo/youtube"})
    assert (await client.receive_json())["result"]["seen"] == ["aaaaaaaaaa2"]
    account.mock_state(hass, ConfigEntryState.NOT_LOADED)


def test_parse_smarttube():
    """SmartTube annonce « chaîne • vues • date » à la place de la chaîne seule."""
    from custom_components.jakeo.now import parse_sessions
    from custom_components.jakeo.youtube import is_youtube

    def read(description, app="app.smarttube.fdroid"):
        return parse_sessions(
            f"package={app}\nactive=true\n"
            "state=PlaybackState {state=3, position=1000, buffered position=0, speed=1.0, updated=5000\n"
            f"metadata:size=8, description={description}\nUPTIME\n7.00 9.00\n"
        )

    found = read("La CHUTE, des CHAISES !, \u200eCYRILstudio • 144 426 vues • 31 déc., 2026, null")
    assert (found["title"], found["artist"]) == ("La CHUTE, des CHAISES !", "CYRILstudio")
    assert found["position"] == 3
    found = read("Titre, 4K • CYRILstudio • 144 426 vues • il y a 1 jour, null")
    assert (found["title"], found["artist"]) == ("Titre", "CYRILstudio")
    found = read("Titre, CYRILstudio, null")
    assert (found["title"], found["artist"]) == ("Titre", "CYRILstudio")
    # Une autre appli garde son texte tel quel.
    assert read("A • B, Auteur, null", "com.plexapp.android")["title"] == "A • B"
    for app in ("com.amazon.firetv.youtube", "org.smarttube.stable", "app.smarttube.fdroid", "com.liskovsoft.smarttubetv.beta"):
        assert is_youtube(app)
    assert not is_youtube("com.plexapp.android")


async def test_youtube_play_app(hass, tmp_path, hass_ws_client):
    """La vidéo part dans l'appli choisie ; une appli absente est signalée."""
    sent = []

    async def _adb(call):
        sent.append(call.data["command"])
        missing = "org.smarttube.beta" in call.data["command"]
        text = "Error: Activity not started, unable to resolve Intent { pkg=org.smarttube.beta }" if missing else "Starting: Intent { }"
        hass.states.async_set("media_player.tv", "playing", {"adb_response": text})

    hass.services.async_register("androidtv", "adb_command", _adb)
    touch(tmp_path / "Dune (2021).mkv")
    await _create(hass, tmp_path)
    client = await hass_ws_client(hass)
    play = {"type": "jakeo/youtube_play", "entity_id": "media_player.tv", "video_id": "aaaaaaaaaa1"}
    await client.send_json({"id": 1, **play, "app": "app.smarttube.fdroid"})
    assert (await client.receive_json())["success"]
    assert "-p app.smarttube.fdroid " in sent[0] and "watch?v=aaaaaaaaaa1" in sent[0]
    await client.send_json({"id": 2, **play, "app": "org.smarttube.beta"})
    assert (await client.receive_json())["error"]["code"] == "app_missing"

    # Le compte accompagne la vidéo, protégé pour le shell, et seulement pour SmartTube.
    account = MockConfigEntry(domain="youtube", title="Zoé d'Arc; reboot")
    account.add_to_hass(hass)
    await client.send_json({"id": 3, **play, "app": "app.smarttube.fdroid", "account": account.entry_id})
    assert (await client.receive_json())["result"]["account"] == "Zoé d'Arc; reboot"
    import shlex

    assert shlex.split(sent[-1])[-3:] == ["--es", "account_name", "Zoé d'Arc; reboot"]
    await client.send_json({"id": 4, **play, "account": account.entry_id})
    assert (await client.receive_json())["result"]["account"] is None
    assert "account_name" not in sent[-1]
    # Une entrée d'une autre intégration, ou inconnue, n'est pas un compte.
    jakeo = hass.config_entries.async_entries("jakeo")[0].entry_id
    for number, wrong in enumerate((jakeo, "inconnu"), start=5):
        await client.send_json({"id": number, **play, "app": "app.smarttube.fdroid", "account": wrong})
        assert (await client.receive_json())["result"]["account"] is None
        assert "account_name" not in sent[-1]


async def test_smarttube_without_title(hass):
    """SmartTube joue sans titre la vidéo envoyée par Jakeo : on la reconnaît quand même."""
    from custom_components.jakeo import youtube
    from custom_components.jakeo.now import parse_sessions

    tv, app = "media_player.tv", "app.smarttube.fdroid"
    hass.data["jakeo_youtube"] = {"UC": {"name": "CYRILstudio", "videos": [{"id": "aaaaaaaaaa1", "title": "La CHUTE"}]}}
    # Relevé réel : lecture en cours, description vide ; l'appli officielle est restée derrière.
    raw = (
        "package=com.amazon.firetv.youtube\nactive=false\n"
        "state=PlaybackState {state=3, position=-1, buffered position=0, speed=0.0, updated=26371065\n"
        "metadata:size=4, description=null, null, null\n"
        "package=app.smarttube.fdroid\nactive=true\n"
        "state=PlaybackState {state=3, position=123804, buffered position=126460, speed=1.0, updated=26464597\n"
        "metadata:size=8, description=null, null, null\nUPTIME\n26486.97 76779.31\n"
    )
    assert parse_sessions(raw, app) is None
    youtube.set_launched(hass, tv, app, "zzzzzzzzzzz")  # vidéo inconnue du fil
    assert youtube.launched(hass, tv) is None
    youtube.set_launched(hass, tv, app, "aaaaaaaaaa1")
    now = parse_sessions(raw, app, youtube.launched(hass, tv))
    assert (now["title"], now["artist"], now["position"]) == ("La CHUTE", "CYRILstudio", 146)

    # Un titre annoncé par l'appli l'emporte ; la vidéo envoyée est alors oubliée, passé le délai.
    other = parse_sessions(raw.replace("size=8, description=null, null", "size=8, description=Autre, Chaîne • 3 vues"), app, youtube.launched(hass, tv))
    assert other["title"] == "Autre"
    youtube.check_launched(hass, tv, other)
    assert youtube.launched(hass, tv)
    youtube.launched(hass, tv)["at"] -= 61
    youtube.check_launched(hass, tv, now)
    assert youtube.launched(hass, tv)
    youtube.check_launched(hass, tv, other)
    assert youtube.launched(hass, tv) is None
