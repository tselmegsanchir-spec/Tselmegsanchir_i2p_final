import pygame as pg
import json
from src.utils import GameSettings
from src.utils.definition import Monster, Item


class Bag:
    _monsters_data: list[Monster]
    _items_data: list[Item]
    _coins: int

    def __init__(self, monsters_data: list[Monster] | None = None, items_data: list[Item] | None = None, coins: int = 0):
        self._monsters_data = monsters_data if monsters_data else []
        self._items_data = items_data if items_data else []
        self._coins = coins

    def update(self, dt: float):
        pass

    def draw(self, screen: pg.Surface):
        pass

    def to_dict(self) -> dict[str, object]:
        return {
            "monsters": list(self._monsters_data),
            "items": list(self._items_data),
            "coins": self._coins
        }
    @property
    def monsters(self) -> list[Monster]:
        """Exposes _monsters_data as a public attribute named 'monsters'."""
        return self._monsters_data

    @property
    def items(self) -> list[Item]:
        """Exposes _items_data as a public attribute named 'items'."""
        return self._items_data
    
    @property
    def coins(self) -> int:
        """Exposes _coins as a public attribute named 'coins'."""
        return self._coins
    
    def add_coins(self, amount: int) -> None:
        """Add coins to the bag."""
        self._coins += amount
    
    def remove_coins(self, amount: int) -> bool:
        """Remove coins from the bag. Returns True if successful, False if insufficient coins."""
        if self._coins >= amount:
            self._coins -= amount
            return True
        return False
    
    def add_item(self, item: Item) -> None:
        """Add an item to the bag. If item already exists, increment count."""
        for existing_item in self._items_data:
            if existing_item["name"] == item["name"]:
                existing_item["count"] += item["count"]
                return
        self._items_data.append(item)
    
    def remove_item(self, item_name: str, count: int = 1) -> bool:
        """Remove items from the bag. Returns True if successful, False if insufficient items."""
        for existing_item in self._items_data:
            if existing_item["name"] == item_name:
                if existing_item["count"] >= count:
                    existing_item["count"] -= count
                    if existing_item["count"] <= 0:
                        self._items_data.remove(existing_item)
                    return True
                return False
        return False

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Bag":
        monsters = data.get("monsters") or []
        items = data.get("items") or []
        coins = data.get("coins", 0)
        bag = cls(monsters, items, coins)
        return bag