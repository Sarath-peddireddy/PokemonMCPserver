import asyncio
from battle import simulate_battle


def main():
    result = asyncio.run(simulate_battle("pikachu", "charizard", level=50, seed=42))
    for line in result["battle_log"]:
        print(line)
    print(result["winner"])
    print(result["total_turns"]) 
    print(result["remaining_hp"])


if __name__ == "__main__":
    main()


