from pygame import Rect
from .settings import GameSettings
from dataclasses import dataclass
from enum import Enum
from typing import overload, TypedDict, Protocol

MouseBtn = int
Key = int

Direction = Enum('Direction', ['UP', 'DOWN', 'LEFT', 'RIGHT', 'NONE'])

@dataclass
class Position:
    x: float
    y: float
    
    def copy(self):
        return Position(self.x, self.y)
        
    def distance_to(self, other: "Position") -> float:
        return ((self.x - other.x) ** 2 + (self.y - other.y) ** 2) ** 0.5
        
@dataclass
class PositionCamera:
    x: int
    y: int
    
    def copy(self):
        return PositionCamera(self.x, self.y)
        
    def to_tuple(self) -> tuple[int, int]:
        return (self.x, self.y)
        
    def transform_position(self, position: Position) -> tuple[int, int]:
        return (int(position.x) - self.x, int(position.y) - self.y)
        
    def transform_position_as_position(self, position: Position) -> Position:
        return Position(int(position.x) - self.x, int(position.y) - self.y)
        
    def transform_rect(self, rect: Rect) -> Rect:
        return Rect(rect.x - self.x, rect.y - self.y, rect.width, rect.height)

@dataclass
class Teleport:
    pos: Position
    destination: str
    spawn_pos: Position | None = None
    
    @overload
    def __init__(self, x: int, y: int, destination: str) -> None: ...
    @overload
    def __init__(self, pos: Position, destination: str) -> None: ...
    @overload
    def __init__(self, x: int, y: int, destination: str, spawn_x: int, spawn_y: int) -> None: ...

    def __init__(self, *args, **kwargs):
        if isinstance(args[0], Position):
            self.pos = args[0]
            self.destination = args[1]
            if len(args) > 2:
                self.spawn_pos = args[2] if isinstance(args[2], Position) else Position(args[2], args[3])
        else:
            if len(args) == 3:
                x, y, dest = args
                self.pos = Position(x, y)
                self.destination = dest
            elif len(args) == 5:
                x, y, dest, spawn_x, spawn_y = args
                self.pos = Position(x, y)
                self.destination = dest
                self.spawn_pos = Position(spawn_x, spawn_y)
    
    def to_dict(self):
        result = {
            "x": self.pos.x // GameSettings.TILE_SIZE,
            "y": self.pos.y // GameSettings.TILE_SIZE,
            "destination": self.destination
        }
        if self.spawn_pos is not None:
            result["spawn_x"] = self.spawn_pos.x // GameSettings.TILE_SIZE
            result["spawn_y"] = self.spawn_pos.y // GameSettings.TILE_SIZE
        return result
    
    @classmethod
    def from_dict(cls, data: dict):
        x = data["x"] * GameSettings.TILE_SIZE
        y = data["y"] * GameSettings.TILE_SIZE
        dest = data["destination"]
        if "spawn_x" in data and "spawn_y" in data:
            spawn_x = data["spawn_x"] * GameSettings.TILE_SIZE
            spawn_y = data["spawn_y"] * GameSettings.TILE_SIZE
            return cls(x, y, dest, spawn_x, spawn_y)
        return cls(x, y, dest)
    
class Monster(TypedDict, total=False):
    """Shape stored for each monster in the bag and fights."""
    name: str
    hp: int
    max_hp: int
    level: int
    sprite_path: str
    # New combat fields
    element: str          # e.g. "Water", "Fire", "Grass"
    attack: int           # Base attack power (replaces legacy 'damage')
    defense: int          # Reduces incoming damage
    stage: int            # Evolution stage (1 = base form)
    evolution: dict       # Metadata about the next evolution (see catch_pokemon.py)
    damage: int           # Legacy field kept for backward compatibility

class Item(TypedDict):
    name: str
    count: int
    sprite_path: str