import math
import random
from typing import List, Dict, Any, Optional
import asyncio

from data import get_pokemon_data

TYPE_EFFECTIVENESS: Dict[str, Dict[str, float]] = {
    "normal": {"rock": 0.5, "ghost": 0.0, "steel": 0.5},
    "fire": {"fire": 0.5, "water": 0.5, "grass": 2.0, "ice": 2.0, "bug": 2.0, "rock": 0.5, "dragon": 0.5, "steel": 2.0},
    "water": {"fire": 2.0, "water": 0.5, "grass": 0.5, "ground": 2.0, "rock": 2.0, "dragon": 0.5},
    "electric": {"water": 2.0, "electric": 0.5, "grass": 0.5, "ground": 0.0, "flying": 2.0, "dragon": 0.5},
    "grass": {"fire": 0.5, "water": 2.0, "grass": 0.5, "poison": 0.5, "ground": 2.0, "flying": 0.5, "bug": 0.5, "rock": 2.0, "dragon": 0.5, "steel": 0.5},
    "ice": {"fire": 0.5, "water": 0.5, "grass": 2.0, "ice": 0.5, "ground": 2.0, "flying": 2.0, "dragon": 2.0, "steel": 0.5},
    "fighting": {"normal": 2.0, "ice": 2.0, "poison": 0.5, "flying": 0.5, "psychic": 0.5, "bug": 0.5, "rock": 2.0, "ghost": 0.0, "dark": 2.0, "steel": 2.0, "fairy": 0.5},
    "poison": {"grass": 2.0, "poison": 0.5, "ground": 0.5, "rock": 0.5, "ghost": 0.5, "steel": 0.0, "fairy": 2.0},
    "ground": {"fire": 2.0, "electric": 2.0, "grass": 0.5, "poison": 2.0, "flying": 0.0, "bug": 0.5, "rock": 2.0, "steel": 2.0},
    "flying": {"electric": 0.5, "grass": 2.0, "fighting": 2.0, "bug": 2.0, "rock": 0.5, "steel": 0.5},
    "psychic": {"fighting": 2.0, "poison": 2.0, "psychic": 0.5, "dark": 0.0, "steel": 0.5},
    "bug": {"fire": 0.5, "grass": 2.0, "fighting": 0.5, "poison": 0.5, "flying": 0.5, "psychic": 2.0, "ghost": 0.5, "dark": 2.0, "steel": 0.5, "fairy": 0.5},
    "rock": {"fire": 2.0, "ice": 2.0, "fighting": 0.5, "ground": 0.5, "flying": 2.0, "bug": 2.0, "steel": 0.5},
    "ghost": {"normal": 0.0, "psychic": 2.0, "ghost": 2.0, "dark": 0.5},
    "dragon": {"dragon": 2.0, "steel": 0.5, "fairy": 0.0},
    "dark": {"fighting": 0.5, "psychic": 2.0, "ghost": 2.0, "dark": 0.5, "fairy": 0.5},
    "steel": {"fire": 0.5, "water": 0.5, "electric": 0.5, "ice": 2.0, "rock": 2.0, "fairy": 2.0, "steel": 0.5},
    "fairy": {"fire": 0.5, "fighting": 2.0, "poison": 0.5, "dragon": 2.0, "dark": 2.0, "steel": 0.5}
}

STATUS_MOVES = {
    "thunder-wave": "paralysis",
    "will-o-wisp": "burn",
    "toxic": "poison",
    "poison-powder": "poison",
    "glare": "paralysis",
}

PARALYSIS_SKIP_CHANCE = 0.25
PARALYSIS_SPEED_MULTIPLIER = 0.5
BURN_ATTACK_MULTIPLIER = 0.5
DOT_FRACTION = 1.0 / 8.0


def _stab(move_type: str, user_types: List[str]) -> float:
    return 1.5 if move_type and move_type in user_types else 1.0


def _type_multiplier(move_type: str, target_types: List[str]) -> float:
    mult = 1.0
    for tt in target_types:
        mult *= TYPE_EFFECTIVENESS.get(move_type, {}).get(tt, 1.0)
    return mult


def _choose_default_moves(p: Dict[str, Any]) -> List[str]:
    mv = sorted([m for m in p.get("moves", []) if m.get("power")], key=lambda x: x.get("power", 0), reverse=True)
    names = [m["name"] for m in mv[:4]]
    if len(names) < 4:
        extra = [m["name"] for m in p.get("moves", []) if m["name"] not in names]
        names.extend(extra[: 4 - len(names)])
    return names[:4] if names else [m["name"] for m in p.get("moves", [])[:4]]


def _move_by_name(p: Dict[str, Any], name: str) -> Optional[Dict[str, Any]]:
    for m in p.get("moves", []):
        if m.get("name") == name:
            return m
    return None


def _effective_speed(base_speed: int, status: Optional[str]) -> int:
    s = base_speed
    if status == "paralysis":
        s = int(s * PARALYSIS_SPEED_MULTIPLIER)
    return max(1, s)


def _effective_attack(stats: Dict[str, int], damage_class: str, status: Optional[str]) -> float:
    if damage_class == "physical":
        atk = stats.get("attack", 0)
        if status == "burn":
            atk = atk * BURN_ATTACK_MULTIPLIER
        return float(atk)
    return float(stats.get("special_attack", 0))


def _effective_defense(stats: Dict[str, int], damage_class: str) -> float:
    if damage_class == "physical":
        return float(stats.get("defense", 0))
    return float(stats.get("special_defense", 0))


def _apply_dot(hp: int, max_hp: int, status: Optional[str]) -> int:
    if status in ("burn", "poison"):
        dmg = max(1, int(max_hp * DOT_FRACTION))
        hp = max(0, hp - dmg)
    return hp


def _can_act(rng: random.Random, status: Optional[str]) -> bool:
    if status == "paralysis":
        return rng.random() >= PARALYSIS_SKIP_CHANCE
    return True


def _calc_damage(rng: random.Random, level: int, power: int, atk: float, defe: float, stab: float, typemult: float) -> int:
    if defe <= 0:
        defe = 1.0
    base = ((2 * level / 5 + 2) * power * (atk / defe) / 50) + 2
    rand = rng.uniform(0.85, 1.0)
    dmg = int(max(1, math.floor(base * stab * typemult * rand)))
    return dmg


async def simulate_battle(pokemon1: str, pokemon2: str, moves1: Optional[List[str]] = None, moves2: Optional[List[str]] = None, level: int = 50, seed: int = 42) -> Dict[str, Any]:
    rng = random.Random(seed)
    p1 = await get_pokemon_data(pokemon1)
    p2 = await get_pokemon_data(pokemon2)
    m1 = moves1 or _choose_default_moves(p1)
    m2 = moves2 or _choose_default_moves(p2)
    s1 = p1["base_stats"]
    s2 = p2["base_stats"]
    hp1_max = s1["hp"] * 2 + level + 10
    hp2_max = s2["hp"] * 2 + level + 10
    hp1 = hp1_max
    hp2 = hp2_max
    status1 = None
    status2 = None
    turn = 0
    idx1 = 0
    idx2 = 0
    log_struct = []
    log_lines: List[str] = []
    while hp1 > 0 and hp2 > 0 and turn < 1000:
        turn += 1
        sp1 = _effective_speed(s1["speed"], status1)
        sp2 = _effective_speed(s2["speed"], status2)
        first = 1 if sp1 > sp2 else 2 if sp2 > sp1 else (1 if rng.random() < 0.5 else 2)
        order = [first, 2 if first == 1 else 1]
        for actor in order:
            if hp1 <= 0 or hp2 <= 0:
                break
            if actor == 1:
                user = p1
                target = p2
                stats_u = s1
                stats_t = s2
                hp_u = hp1
                hp_t = hp2
                status_u = status1
                status_t = status2
                move_name = m1[idx1 % max(1, len(m1))] if m1 else None
                idx1 += 1
            else:
                user = p2
                target = p1
                stats_u = s2
                stats_t = s1
                hp_u = hp2
                hp_t = hp1
                status_u = status2
                status_t = status1
                move_name = m2[idx2 % max(1, len(m2))] if m2 else None
                idx2 += 1
            acted = False
            if not _can_act(rng, status_u):
                log_struct.append({"turn": turn, "actor": user["name"], "event": "paralyzed_cant_move"})
                log_lines.append(f"Turn {turn}: {user['name'].capitalize()} is paralyzed! It can’t move!")
                acted = True
            else:
                move = _move_by_name(user, move_name) if move_name else None
                if not move:
                    log_struct.append({"turn": turn, "actor": user["name"], "event": "no_move"})
                    acted = True
                else:
                    acc = move.get("accuracy")
                    if acc is not None and rng.randint(1, 100) > int(acc):
                        log_struct.append({"turn": turn, "actor": user["name"], "move": move["name"], "event": "miss"})
                        log_lines.append(f"Turn {turn}: {user['name'].capitalize()} used {move['name'].replace('-', ' ').title()}! It missed!")
                        acted = True
                    else:
                        if move.get("damage_class") in ("physical", "special") and move.get("power"):
                            atk = _effective_attack(stats_u, move["damage_class"], status_u)
                            defe = _effective_defense(stats_t, move["damage_class"])
                            stab = _stab(move.get("type"), user.get("types", []))
                            typem = _type_multiplier(move.get("type"), target.get("types", []))
                            dmg = _calc_damage(rng, level, int(move.get("power")), atk, defe, stab, typem)
                            hp_t = max(0, hp_t - dmg)
                            log_struct.append({"turn": turn, "actor": user["name"], "move": move["name"], "damage": dmg, "target_hp": hp_t, "type_multiplier": typem})
                            move_name_fmt = move["name"].replace("-", " ").title()
                            line = f"Turn {turn}: {user['name'].capitalize()} used {move_name_fmt}!"
                            if typem > 1.0:
                                line += " It’s super effective!"
                            elif typem < 1.0:
                                line += " It’s not very effective..."
                            line += f" {target['name'].capitalize()} took {dmg} damage (HP left: {hp_t})."
                            if hp_t == 0:
                                line += f" {target['name'].capitalize()} fainted!"
                            log_lines.append(line)
                        else:
                            inflict = STATUS_MOVES.get(move.get("name"))
                            if inflict and not status_t:
                                status_t = inflict
                                log_struct.append({"turn": turn, "actor": user["name"], "move": move["name"], "status_inflicted": inflict})
                                status_word = "paralyzed" if inflict == "paralysis" else "burned" if inflict == "burn" else "poisoned"
                                log_lines.append(f"Turn {turn}: {target['name'].capitalize()} is {status_word}!")
                            else:
                                log_struct.append({"turn": turn, "actor": user["name"], "move": move["name"], "event": "no_effect"})
                        acted = True
            if acted:
                if actor == 1:
                    hp2 = hp_t
                    status2 = status_t
                else:
                    hp1 = hp_t
                    status1 = status_t
            if hp1 <= 0 or hp2 <= 0:
                break
        if hp1 > 0:
            before = hp1
            hp1 = _apply_dot(hp1, hp1_max, status1)
            lost = before - hp1
            if lost > 0:
                if status1 == "burn":
                    log_lines.append(f"{p1['name'].capitalize()} is hurt by burn!")
                elif status1 == "poison":
                    log_lines.append(f"{p1['name'].capitalize()} is poisoned! It loses {lost} HP.")
        if hp2 > 0:
            before = hp2
            hp2 = _apply_dot(hp2, hp2_max, status2)
            lost = before - hp2
            if lost > 0:
                if status2 == "burn":
                    log_lines.append(f"{p2['name'].capitalize()} is hurt by burn!")
                elif status2 == "poison":
                    log_lines.append(f"{p2['name'].capitalize()} is poisoned! It loses {lost} HP.")
        log_struct.append({"turn": turn, "end_hp": {p1["name"]: hp1, p2["name"]: hp2}, "status": {p1["name"]: status1, p2["name"]: status2}})
    winner = p1["name"] if hp1 > 0 and hp2 <= 0 else p2["name"] if hp2 > 0 and hp1 <= 0 else (p1["name"] if hp1 >= hp2 else p2["name"])
    return {
        "winner": winner,
        "total_turns": turn,
        "remaining_hp": {p1["name"]: hp1, p2["name"]: hp2},
        "battle_log": log_lines,
    }


