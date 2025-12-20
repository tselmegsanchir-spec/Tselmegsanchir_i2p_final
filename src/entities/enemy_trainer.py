from __future__ import annotations
import pygame
import random
import copy
from enum import Enum
from dataclasses import dataclass
from typing import override

from .entity import Entity
from src.sprites import Sprite
from src.core import GameManager
from src.core.services import input_manager, scene_manager
from src.utils import GameSettings, Direction, Position, PositionCamera


class EnemyTrainerClassification(Enum):
    STATIONARY = "stationary"

@dataclass
class IdleMovement:
    def update(self, enemy: "EnemyTrainer", dt: float) -> None:
        return

class EnemyTrainer(Entity):
    classification: EnemyTrainerClassification
    max_tiles: int | None
    _movement: IdleMovement
    warning_sign: Sprite
    detected: bool
    los_direction: Direction
    ui_font: pygame.font.Font
    fight_text_surf: pygame.Surface
    monster: dict  # The pokemon this trainer uses in battle

    @override
    def __init__(
        self,
        x: float,
        y: float,
        game_manager: GameManager,
        classification: EnemyTrainerClassification = EnemyTrainerClassification.STATIONARY,
        max_tiles: int | None = 2,
        facing: Direction | None = None,
    ) -> None:
        super().__init__(x, y, game_manager)
        self.classification = classification
        self.max_tiles = max_tiles
        if classification == EnemyTrainerClassification.STATIONARY:
            self._movement = IdleMovement()
            if facing is None:
                raise ValueError("Idle EnemyTrainer requires a 'facing' Direction at instantiation")
            self._set_direction(facing)
        else:
            raise ValueError("Invalid classification")
        self.warning_sign = Sprite("exclamation.png", (GameSettings.TILE_SIZE // 2, GameSettings.TILE_SIZE // 2))
        self.warning_sign.update_pos(Position(x + GameSettings.TILE_SIZE // 4, y - GameSettings.TILE_SIZE // 2))
        self.detected = False
        self.ui_font = pygame.font.Font(None, 24)
        self.fight_text_surf = self.ui_font.render("Press T to Fight", True, (255, 255, 255))
        # Initialize with a placeholder monster (will be assigned later)
        self.monster = None
    @override
    def update(self, dt: float) -> None:
        self._movement.update(self, dt)
        self._has_los_to_player()
        if self.detected and input_manager.key_pressed(pygame.K_t):
            # Store reference to this trainer in game scene for fight scene to access
            game_scene = scene_manager._scenes.get("game")
            if game_scene and hasattr(game_scene, "game_manager"):
                game_scene.current_battle_trainer = self
            scene_manager.change_scene("fight") 
            
        self.animation.update_pos(self.position)

    @override
    def draw(self, screen: pygame.Surface, camera: PositionCamera) -> None:
        super().draw(screen, camera)
        if self.detected:
            self.warning_sign.draw(screen, camera)
            screen_pos = camera.transform_position(self.position)
            text_x = screen_pos[0] + (GameSettings.TILE_SIZE // 2) - (self.fight_text_surf.get_width() // 2)
            text_y = screen_pos[1] - 60 
            screen.blit(self.fight_text_surf, (text_x, text_y))
        if GameSettings.DRAW_HITBOXES:
            los_rects = self._get_los_rect()
            if los_rects is not None:
                for los_rect in los_rects:
                    pygame.draw.rect(screen, (255, 255, 0), camera.transform_rect(los_rect), 1)

    def _set_direction(self, direction: Direction) -> None:
        self.direction = direction
        if direction == Direction.RIGHT:
            self.animation.switch("right")
        elif direction == Direction.LEFT:
            self.animation.switch("left")
        elif direction == Direction.DOWN:
            self.animation.switch("down")
        else:
            self.animation.switch("up")
        self.los_direction = self.direction

    def _get_los_rect(self) -> list[pygame.Rect] | None:
        '''
        Create hitboxes to detect line of sight of the enemies towards the player
        Returns a list of rectangles extending max_tiles number of tiles in front of the NPC
        Each rectangle represents one tile in the detection area
        '''
        if self.max_tiles is None:
            return None
        
        tile_size = GameSettings.TILE_SIZE
        los_rects = []
        
        # NPC iin urd tald ni max_tiles iin tootoi rectangle uusgeh
        for i in range(1, self.max_tiles + 1):
            if self.los_direction == Direction.UP:
                # NPC deesh,
                los_rect = pygame.Rect(
                    self.position.x,
                    self.position.y - (tile_size * i),  #deeshee
                    tile_size,
                    tile_size
                )
            elif self.los_direction == Direction.DOWN:
                # NPC dooshoo,
                los_rect = pygame.Rect(
                    self.position.x,
                    self.position.y + (tile_size * i),  #dooshoo
                    tile_size,
                    tile_size
                )
            elif self.los_direction == Direction.LEFT:
                # zuun
                los_rect = pygame.Rect(
                    self.position.x - (tile_size * i),  #zuun
                    self.position.y,
                    tile_size,
                    tile_size
                )
            elif self.los_direction == Direction.RIGHT:
                # baruun
                los_rect = pygame.Rect(
                    self.position.x + (tile_size * i),  # baruun 
                    self.position.y,
                    tile_size,
                    tile_size
                )
            else:
                return None
            
            los_rects.append(los_rect)
        
        return los_rects

    def _has_los_to_player(self) -> None:
        '''
        Check if player is within line of sight of the enemy trainer
        Player must be within max_tiles distance in front of the NPC (in the facing direction)
        '''
        player = self.game_manager.player
        if player is None:
            self.detected = False
            return
        
        los_rects = self._get_los_rect()
        if los_rects is None or len(los_rects) == 0:
            self.detected = False
            return
        
        # shineer rectangluud uusgeh
        player_rect = pygame.Rect(
            player.position.x,
            player.position.y,
            GameSettings.TILE_SIZE,
            GameSettings.TILE_SIZE
        )
        
        # ter uusgesen rectangluud deer ni bi ireed zogsson eseh
        detected = False
        for los_rect in los_rects:
            if los_rect.colliderect(player_rect):
                detected = True
                break
        
        if detected:
            self.detected = True
            # NPC iin deer ni anhaaruulgiin temdeg
            self.warning_sign.update_pos(
                Position(
                    self.position.x + GameSettings.TILE_SIZE // 4,
                    self.position.y - GameSettings.TILE_SIZE // 2
                )
            )
        else:
            self.detected = False

    def assign_random_monster(self, available_pokemon: list[dict], used_pokemon_names: set[str] | None = None) -> None:
        """
        Assign a random pokemon to this trainer, excluding neutral type pokemon.
        If used_pokemon_names is provided, will avoid those names to ensure uniqueness.
        """
        if used_pokemon_names is None:
            used_pokemon_names = set()
        
        # Filter out already used pokemon and neutral pokemon
        available = [p for p in available_pokemon 
                    if p["name"] not in used_pokemon_names 
                    and p.get("element", "Neutral") != "Neutral"]
        
        # If all non-neutral pokemon are used, allow any non-neutral pokemon
        if not available:
            available = [p for p in available_pokemon 
                        if p.get("element", "Neutral") != "Neutral"]
        
        # If still no available (all are neutral), fall back to any pokemon
        if not available:
            available = available_pokemon
        
        # Pick a random pokemon and create a copy for this trainer
        chosen = random.choice(available)
        self.monster = copy.deepcopy(chosen)
        # Ensure HP is at max
        self.monster["hp"] = self.monster["max_hp"]
        # Add bonus stats (enemy trainers can have slight variations)
        self.monster["bonus_attack"] = 0
        self.monster["bonus_defense"] = 0
    
    @classmethod
    @override
    def from_dict(cls, data: dict, game_manager: GameManager) -> "EnemyTrainer":
        classification = EnemyTrainerClassification(data.get("classification", "stationary"))
        max_tiles = data.get("max_tiles")
        facing_val = data.get("facing")
        facing: Direction | None = None
        if facing_val is not None:
            if isinstance(facing_val, str):
                facing = Direction[facing_val]
            elif isinstance(facing_val, Direction):
                facing = facing_val
        if facing is None and classification == EnemyTrainerClassification.STATIONARY:
            facing = Direction.DOWN
        trainer = cls(
            data["x"] * GameSettings.TILE_SIZE,
            data["y"] * GameSettings.TILE_SIZE,
            game_manager,
            classification,
            max_tiles,
            facing,
        )
        # Monster will be assigned later during initialization
        return trainer

    @override
    def to_dict(self) -> dict[str, object]:
        base: dict[str, object] = super().to_dict()
        base["classification"] = self.classification.value
        base["facing"] = self.direction.name
        base["max_tiles"] = self.max_tiles
        return base