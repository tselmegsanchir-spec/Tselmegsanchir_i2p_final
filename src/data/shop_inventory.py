from typing import TypedDict
from src.utils.definition import Item

class ShopItem(TypedDict):
    name: str
    price: int  # Price to buy from shop
    sprite_path: str
    count: int  # Available quantity in shop (can be -1 for unlimited)

# Default shop inventory
DEFAULT_SHOP_ITEMS: list[ShopItem] = [
    {
        "name": "Heal Potion",
        "price": 50,
        "sprite_path": "ingame_ui/potion.png",
        "count": -1  # Unlimited
    },
    {
        "name": "Strength Potion",
        "price": 70,
        "sprite_path": "ingame_ui/baricon5.png",
        "count": -1  # Unlimited
    },
    {
        "name": "Defense Potion",
        "price": 70,
        "sprite_path": "ingame_ui/baricon6.png",
        "count": -1  # Unlimited
    },
    {
        "name": "Pokeball",
        "price": 100,
        "sprite_path": "ingame_ui/ball.png",
        "count": -1  # Unlimited
    },
    {
        "name": "Coins",
        "price": 1,  # Can't buy coins, but needed for sell price reference
        "sprite_path": "ingame_ui/coin.png",
        "count": -1
    }
]

