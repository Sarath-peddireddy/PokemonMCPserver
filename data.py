import os
import json
import asyncio
from pathlib import Path
import httpx

CACHE_DIR = Path(".cache")
POKEMON_CACHE = CACHE_DIR / "pokemon"
MOVE_CACHE = CACHE_DIR / "move"
SPECIES_CACHE = CACHE_DIR / "species"
EVOL_CACHE = CACHE_DIR / "evolution"

API_BASE = "https://pokeapi.co/api/v2"

for d in [POKEMON_CACHE, MOVE_CACHE, SPECIES_CACHE, EVOL_CACHE]:
    d.mkdir(parents=True, exist_ok=True)


def _slug(name: str) -> str:
    return name.lower().strip().replace(" ", "-")


def _cache_path(kind: str, key: str) -> Path:
    if kind == "pokemon":
        return POKEMON_CACHE / f"{_slug(key)}.json"
    if kind == "move":
        return MOVE_CACHE / f"{_slug(key)}.json"
    if kind == "species":
        return SPECIES_CACHE / f"{_slug(key)}.json"
    if kind == "evolution":
        return EVOL_CACHE / f"{_slug(key)}.json"
    raise ValueError("invalid cache kind")


def _read_cache(kind: str, key: str):
    p = _cache_path(kind, key)
    if p.exists():
        with p.open("r", encoding="utf-8") as f:
            return json.load(f)
    return None


def _write_cache(kind: str, key: str, data):
    p = _cache_path(kind, key)
    with p.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


async def _get_json(client: httpx.AsyncClient, url: str):
    r = await client.get(url, timeout=30.0)
    r.raise_for_status()
    return r.json()


async def fetch_move(client: httpx.AsyncClient, name_or_id: str):
    cached = _read_cache("move", name_or_id)
    if cached is not None:
        return cached
    data = await _get_json(client, f"{API_BASE}/move/{_slug(name_or_id)}/")
    effect = None
    for e in data.get("effect_entries", []):
        if e.get("language", {}).get("name") == "en":
            effect = e.get("short_effect")
            break
    move = {
        "name": data.get("name"),
        "type": data.get("type", {}).get("name"),
        "power": data.get("power"),
        "accuracy": data.get("accuracy"),
        "pp": data.get("pp"),
        "damage_class": data.get("damage_class", {}).get("name"),
        "short_effect": effect,
    }
    _write_cache("move", move["name"], move)
    return move


def _extract_evolution_chain(chain):
    out = []
    def walk(node):
        out.append(node.get("species", {}).get("name"))
        for nxt in node.get("evolves_to", []):
            walk(nxt)
    walk(chain)
    return [x for x in out if x]


async def fetch_pokemon(name_or_id: str):
    cached = _read_cache("pokemon", name_or_id)
    if cached is not None:
        return cached
    async with httpx.AsyncClient() as client:
        p = await _get_json(client, f"{API_BASE}/pokemon/{_slug(name_or_id)}/")
        species = await _get_json(client, p["species"]["url"]) if p.get("species") else None
        evol = None
        if species and species.get("evolution_chain"):
            evol = await _get_json(client, species["evolution_chain"]["url"]) 
        stats = {s["stat"]["name"].replace("-", "_"): s["base_stat"] for s in p.get("stats", [])}
        types = [t["type"]["name"] for t in p.get("types", [])]
        abilities = [a["ability"]["name"] for a in p.get("abilities", [])]
        move_names = [m["move"]["name"] for m in p.get("moves", [])]
        moves = []
        if move_names:
            sem = asyncio.Semaphore(10)
            async def fetch_one(mn):
                async with sem:
                    try:
                        return await fetch_move(client, mn)
                    except Exception:
                        return None
            fetched = await asyncio.gather(*[fetch_one(mn) for mn in move_names])
            moves = [m for m in fetched if m]
        evo_chain = _extract_evolution_chain(evol.get("chain")) if evol else []
        data = {
            "id": p.get("id"),
            "name": p.get("name"),
            "base_stats": {
                "hp": stats.get("hp", 0),
                "attack": stats.get("attack", 0),
                "defense": stats.get("defense", 0),
                "special_attack": stats.get("special_attack", 0),
                "special_defense": stats.get("special_defense", 0),
                "speed": stats.get("speed", 0),
            },
            "types": types,
            "abilities": abilities,
            "moves": moves,
            "evolution_chain": evo_chain,
        }
        _write_cache("pokemon", data["name"], data)
        return data


async def get_pokemon_data(name_or_id: str):
    try:
        return await fetch_pokemon(name_or_id)
    except httpx.HTTPStatusError as e:
        raise ValueError("pokemon not found") from e


