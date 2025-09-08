# Pokémon Battle Simulation MCP Server

This MCP server exposes:
- pokemon://{name} resource returning normalized Pokémon data from PokéAPI with local caching
- simulate tool running a deterministic battle simulation with announcer-style logs

## Prerequisites
- Python 3.11.x
- Internet access for the first run (to build cache). Offline works after cache is populated

Check Python (PowerShell)
```
python --version
```

## Clone and Setup (PowerShell)
1) Clone
```
git clone <repo-url> pokemon-mcp
cd pokemon-mcp
```
2) Create virtual environment
```
python -m venv .venv
```
3) Upgrade pip
```
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```
4) Install dependencies
```
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Quick Test (Pikachu vs Charizard)
```
.\.venv\Scripts\python.exe test_battle.py
```
Expected: announcer-style lines printed in order, then winner, total_turns, remaining_hp

## Start the MCP Server (STDIO transport)
```
.\.venv\Scripts\python.exe -c "import server; server.main()"
```
You should see the FastMCP banner. The server waits for an MCP client to connect.
Press Ctrl+C to stop.

## Using the MCP Resource and Tool (PowerShell)
With an MCP-compatible client (e.g., MCP Inspector):
- Resource:
  - URI: `pokemon://pikachu`
- Tool:
  - name: `simulate`
  - args:
```
{"pokemon1":"pikachu","pokemon2":"charizard","level":50,"seed":42}
```

Example tool response (shape):
```json
{
  "winner": "charizard",
  "total_turns": 2,
  "remaining_hp": {"pikachu": 0, "charizard": 195},
  "battle_log": [
    "Turn 1: Charizard used Hyper Beam! Pikachu took 126 damage (HP left: 4).",
    "Turn 1: Pikachu used Focus Punch! It’s not very effective... Charizard took 21 damage (HP left: 195).",
    "Turn 2: Charizard used Focus Punch! Pikachu took 122 damage (HP left: 0). Pikachu fainted!"
  ]
}
```

## Caching and Offline Use
- First run fetches data from PokéAPI and stores JSON under `.cache/pokemon`, `.cache/move`, `.cache/species`, `.cache/evolution`
- After data for specific Pokémon is cached, simulations and resource calls for those Pokémon work offline

Pre-warm cache (PowerShell):
```
.\.venv\Scripts\python.exe - << 'PY'
import asyncio
from data import get_pokemon_data
async def main():
    for n in ["pikachu","charizard","bulbasaur","squirtle","charmander"]:
        print("Fetching", n)
        await get_pokemon_data(n)
asyncio.run(main())
PY
```

## Troubleshooting (PowerShell)
- Cannot activate venv (ExecutionPolicy): use venv executables directly
  - Example: `.\.venv\Scripts\python.exe test_battle.py`
- `ModuleNotFoundError: httpx` or similar: install deps
  - `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`
- Name not found: use lowercase canonical names (e.g., `charizard`)
- Network timeouts: check connectivity or try again later; cache enables offline after first success

## Development Notes
- Resource: `pokemon://{name}` returns normalized JSON with base_stats, types, abilities, moves (type, power, accuracy, damage_class, short_effect), evolution_chain
- Tool: `simulate` supports optional `moves1`, `moves2`; defaults to four strongest moves by power
- Deterministic: set `seed` for reproducible outcomes

## License
- Add your license of choice here
