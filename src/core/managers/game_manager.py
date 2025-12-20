from __future__ import annotations
from src.utils import Logger, GameSettings, Position, Teleport
import json, os
import pygame as pg
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.maps.map import Map
    from src.entities.player import Player
    from src.entities.enemy_trainer import EnemyTrainer
    from src.entities.seller import Seller
    from src.entities.evolver_npc import EvolverNPC
    from src.data.bag import Bag

class GameManager:
    # Entities
    player: Player | None
    enemy_trainers: dict[str, list[EnemyTrainer]]
    sellers: dict[str, list["Seller"]]
    evolver_npcs: dict[str, list["EvolverNPC"]]
    bag: "Bag"
    
    # Map properties
    current_map_key: str
    maps: dict[str, Map]
    
    # Changing Scene properties
    should_change_scene: bool
    next_map: str
    next_spawn: Position | None
    
    def __init__(self, maps: dict[str, Map], start_map: str, 
                 player: Player | None,
                 enemy_trainers: dict[str, list[EnemyTrainer]], 
                 sellers: dict[str, list["Seller"]] | None = None,
                 bag: Bag | None = None):
                     
        from src.data.bag import Bag
        # Game Properties
        self.maps = maps
        self.current_map_key = start_map
        self.player = player
        self.enemy_trainers = enemy_trainers
        self.sellers = sellers if sellers is not None else {}
        # Ensure evolver NPCs dict exists even if not provided in save data
        self.evolver_npcs = {}
        self.bag = bag if bag is not None else Bag([], [])
        
        # Check If you should change scene
        self.should_change_scene = False
        self.next_map = ""
        self.next_spawn = None
        
    @property
    def current_map(self) -> Map:
        return self.maps[self.current_map_key]
        
    @property
    def current_enemy_trainers(self) -> list[EnemyTrainer]:
        return self.enemy_trainers.get(self.current_map_key, [])
    
    @property
    def current_sellers(self) -> list["Seller"]:
        return self.sellers.get(self.current_map_key, [])
    
    @property
    def current_evolver_npcs(self) -> list["EvolverNPC"]:
        """Return evolver NPCs on the current map (empty if none)."""
        return self.evolver_npcs.get(self.current_map_key, [])
        
    @property
    def current_teleporter(self) -> list[Teleport]:
        return self.maps[self.current_map_key].teleporters
    
    def switch_map(self, target: str, spawn_pos: Position | None = None) -> None:
        if target not in self.maps:
            Logger.warning(f"Map '{target}' not loaded; cannot switch.")
            return
        
        self.next_map = target
        self.next_spawn = spawn_pos
        self.should_change_scene = True
            
    def try_switch_map(self) -> None:
        if self.should_change_scene:
            self.current_map_key = self.next_map
            self.next_map = ""
            self.should_change_scene = False
            if self.player:
                if self.next_spawn is not None:
                    self.player.position = self.next_spawn.copy()
                else:
                    self.player.position = self.maps[self.current_map_key].spawn.copy()
            self.next_spawn = None
            
    def check_collision(self, rect: pg.Rect) -> bool:
        if self.maps[self.current_map_key].check_collision(rect):
            return True
        for entity in self.enemy_trainers.get(self.current_map_key, []):
            if rect.colliderect(entity.animation.rect):
                return True
        for entity in self.sellers.get(self.current_map_key, []):
            if rect.colliderect(entity.animation.rect):
                return True
        for entity in self.evolver_npcs.get(self.current_map_key, []):
            if rect.colliderect(entity.animation.rect):
                return True
        
        return False
        
    def save(self, path: str) -> None:
        
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)
        Logger.info(f"Game saved to {path}")
        
             
    @classmethod
    def load(cls, path: str) -> "GameManager | None":
        if not os.path.exists(path):
            Logger.error(f"No file found: {path}, ignoring load function")
            return None

        with open(path, "r") as f:
            data = json.load(f)
        return cls.from_dict(data)

    def to_dict(self) -> dict[str, object]:
        map_blocks: list[dict[str, object]] = []
        for key, m in self.maps.items():
            block = m.to_dict()
            block["enemy_trainers"] = [t.to_dict() for t in self.enemy_trainers.get(key, [])]
            block["sellers"] = [s.to_dict() for s in self.sellers.get(key, [])]
            block["evolver_npcs"] = [e.to_dict() for e in self.evolver_npcs.get(key, [])]
            # spawn = self.player_spawns.get(key)
            # block["player"] = {
            #     "x": spawn["x"] / GameSettings.TILE_SIZE,
            #     "y": spawn["y"] / GameSettings.TILE_SIZE
            # }
            map_blocks.append(block)
        return {
            "map": map_blocks,
            "current_map": self.current_map_key,
            "player": self.player.to_dict() if self.player is not None else None,
            "bag": self.bag.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "GameManager":
        from src.maps.map import Map
        from src.entities.player import Player
        from src.entities.enemy_trainer import EnemyTrainer
        from src.entities.seller import Seller
        from src.data.bag import Bag
        
        Logger.info("Loading maps")
        maps_data = data["map"]
        maps: dict[str, Map] = {}
        player_spawns: dict[str, Position] = {}
        trainers: dict[str, list[EnemyTrainer]] = {}
        sellers: dict[str, list[Seller]] = {}

        for entry in maps_data:
            path = entry["path"]
            maps[path] = Map.from_dict(entry)
            sp = entry.get("player")
            if sp:
                player_spawns[path] = Position(
                    sp["x"] * GameSettings.TILE_SIZE,
                    sp["y"] * GameSettings.TILE_SIZE
                )
        current_map = data["current_map"]
        gm = cls(
            maps, current_map,
            None, # Player
            trainers,
            sellers,
            bag=None
        )
        gm.current_map_key = current_map
        
        Logger.info("Loading enemy trainers")
        # Import available pokemon list
        from src.scenes.catch_pokemon import CatchPokemonScene
        available_pokemon = CatchPokemonScene.available_pokemon
        
        for m in data["map"]:
            raw_data = m.get("enemy_trainers", [])
            trainers = [EnemyTrainer.from_dict(t, gm) for t in raw_data]
            # Assign unique random pokemon to each trainer
            used_names = set()
            for trainer in trainers:
                trainer.assign_random_monster(available_pokemon, used_names)
                if trainer.monster:
                    used_names.add(trainer.monster["name"])
            gm.enemy_trainers[m["path"]] = trainers
        
        Logger.info("Loading sellers")
        for m in data["map"]:
            raw_data = m.get("sellers", [])
            gm.sellers[m["path"]] = [Seller.from_dict(t, gm) for t in raw_data]
        
        Logger.info("Loading evolver NPCs")
        from src.entities.evolver_npc import EvolverNPC
        for m in data["map"]:
            raw_data = m.get("evolver_npcs", [])
            gm.evolver_npcs[m["path"]] = [EvolverNPC.from_dict(e, gm) for e in raw_data]
        
        Logger.info("Loading Player")
        if data.get("player"):
            gm.player = Player.from_dict(data["player"], gm)
        
        Logger.info("Loading bag")
        from src.data.bag import Bag as _Bag
        gm.bag = Bag.from_dict(data.get("bag", {})) if data.get("bag") else _Bag([], [])

        return gm