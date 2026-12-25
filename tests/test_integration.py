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

from custom_components.bibliotheque.const import DOMAIN, EVENT_NEW_MEDIA


def touch(path, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


async def _tick(hass, minutes=6):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes))
    await hass.async_block_till_done(wait_background_tasks=True)


async def _create(hass, *paths, kind="films"):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Films", "paths": [str(p) for p in paths], "kind": kind, "scan_interval": 5},
    )
    await hass.async_block_till_done()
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
    await ws.send_json({"id": 1, "type": "bibliotheque/subscribe"})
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
    await hass.async_block_till_done()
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
        flow["flow_id"], {"paths": [str(a), str(b), str(c)], "scan_interval": 10}
    )
    assert done["type"] == "create_entry"
    await hass.async_block_till_done()
    assert hass.states.get("sensor.films_titles").state == "4"
    assert events == []  # le contenu existant du nouveau dossier n'est pas annoncé
    touch(c / "C2.mkv")
    await _tick(hass, 11)
    assert [e.data["title"] for e in events] == ["C2"]

    # Sans dossier : refusé.
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    bad = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"paths": [], "scan_interval": 10}
    )
    assert bad["errors"] == {"paths": "no_path"}
