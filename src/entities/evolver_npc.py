from __future__ import annotations
import pygame
from enum import Enum
from dataclasses import dataclass
from typing import override

from .entity import Entity
from src.sprites import Sprite
from src.core import GameManager
from src.core.services import input_manager, scene_manager
from src.utils import GameSettings, Direction, Position, PositionCamera


class EvolverNPCClassification(Enum):
    STATIONARY = "stationary"

@dataclass
class IdleMovement:
    def update(self, npc: "EvolverNPC", dt: float) -> None:
        return

class EvolverNPC(Entity):
    classification: EvolverNPCClassification
    max_tiles: int | None
    _movement: IdleMovement
    warning_sign: Sprite
    detected: bool
    los_direction: Direction
    ui_font: pygame.font.Font
    talk_text_surf: pygame.Surface

    @override
    def __init__(
        self,
        x: float,
        y: float,
        game_manager: GameManager,
        classification: EvolverNPCClassification = EvolverNPCClassification.STATIONARY,
        max_tiles: int | None = 2,
        facing: Direction | None = None,
    ) -> None:
        super().__init__(x, y, game_manager)
        self.classification = classification
        self.max_tiles = max_tiles
        if classification == EvolverNPCClassification.STATIONARY:
            self._movement = IdleMovement()
            if facing is None:
                raise ValueError("Idle EvolverNPC requires a 'facing' Direction at instantiation")
            self._set_direction(facing)
        else:
            raise ValueError("Invalid classification")
        self.warning_sign = Sprite("exclamation.png", (GameSettings.TILE_SIZE // 2, GameSettings.TILE_SIZE // 2))
        self.warning_sign.update_pos(Position(x + GameSettings.TILE_SIZE // 4, y - GameSettings.TILE_SIZE // 2))
        self.detected = False
        self.ui_font = pygame.font.Font(None, 24)
        self.talk_text_surf = self.ui_font.render("Press E to Talk", True, (255, 255, 255))
    
    @override
    def update(self, dt: float) -> None:
        self._movement.update(self, dt)
        self._has_los_to_player()
        if self.detected and input_manager.key_pressed(pygame.K_e):
            scene_manager.change_scene("conversation")
            
        self.animation.update_pos(self.position)

    @override
    def draw(self, screen: pygame.Surface, camera: PositionCamera) -> None:
        super().draw(screen, camera)
        if self.detected:
            self.warning_sign.draw(screen, camera)
            screen_pos = camera.transform_position(self.position)
            text_x = screen_pos[0] + (GameSettings.TILE_SIZE // 2) - (self.talk_text_surf.get_width() // 2)
            text_y = screen_pos[1] - 60 
            screen.blit(self.talk_text_surf, (text_x, text_y))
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
        if self.max_tiles is None:
            return None
        
        tile_size = GameSettings.TILE_SIZE
        los_rects = []
        
        for i in range(1, self.max_tiles + 1):
            if self.los_direction == Direction.UP:
                los_rect = pygame.Rect(self.position.x, self.position.y - (tile_size * i), tile_size, tile_size)
            elif self.los_direction == Direction.DOWN:
                los_rect = pygame.Rect(self.position.x, self.position.y + (tile_size * i), tile_size, tile_size)
            elif self.los_direction == Direction.LEFT:
                los_rect = pygame.Rect(self.position.x - (tile_size * i), self.position.y, tile_size, tile_size)
            elif self.los_direction == Direction.RIGHT:
                los_rect = pygame.Rect(self.position.x + (tile_size * i), self.position.y, tile_size, tile_size)
            else:
                return None
            los_rects.append(los_rect)
        return los_rects

    def _has_los_to_player(self) -> None:
        player = self.game_manager.player
        if player is None:
            self.detected = False
            return
        
        los_rects = self._get_los_rect()
        if los_rects is None or len(los_rects) == 0:
            self.detected = False
            return
        
        player_rect = pygame.Rect(player.position.x, player.position.y, GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        
        detected = any(los_rect.colliderect(player_rect) for los_rect in los_rects)
        
        if detected:
            self.detected = True
            self.warning_sign.update_pos(
                Position(self.position.x + GameSettings.TILE_SIZE // 4, self.position.y - GameSettings.TILE_SIZE // 2)
            )
        else:
            self.detected = False

    @classmethod
    @override
    def from_dict(cls, data: dict, game_manager: GameManager) -> "EvolverNPC":
        classification = EvolverNPCClassification(data.get("classification", "stationary"))
        max_tiles = data.get("max_tiles")
        facing_val = data.get("facing")
        facing: Direction | None = None
        if facing_val is not None:
            if isinstance(facing_val, str):
                facing = Direction[facing_val]
            elif isinstance(facing_val, Direction):
                facing = facing_val
        if facing is None and classification == EvolverNPCClassification.STATIONARY:
            facing = Direction.DOWN
        trainer = cls(
            data["x"] * GameSettings.TILE_SIZE,
            data["y"] * GameSettings.TILE_SIZE,
            game_manager,
            classification,
            max_tiles,
            facing,
        )
        return trainer

    @override
    def to_dict(self) -> dict[str, object]:
        base: dict[str, object] = super().to_dict()
        base["classification"] = self.classification.value
        base["facing"] = self.direction.name
        base["max_tiles"] = self.max_tiles
        return base