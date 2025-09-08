import asyncio
from typing import Optional, List
from fastmcp import FastMCP
from data import get_pokemon_data
from battle import simulate_battle

mcp = FastMCP("pokemon-mcp-server")


@mcp.resource("pokemon://{name}")
async def pokemon_resource(name: str):
    data = await get_pokemon_data(name)
    return data


@mcp.tool()
async def simulate(pokemon1: str, pokemon2: str, moves1: Optional[List[str]] = None, moves2: Optional[List[str]] = None, level: int = 50, seed: int = 42):
    result = await simulate_battle(pokemon1=pokemon1, pokemon2=pokemon2, moves1=moves1, moves2=moves2, level=level, seed=seed)
    return result


def main():
    mcp.run()


if __name__ == "__main__":
    main()


