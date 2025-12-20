from __future__ import annotations
import pygame as pg
from .entity import Entity
from src.core.services import input_manager
from src.utils import Position, PositionCamera, GameSettings, Logger, Direction
from src.core import GameManager
import math
from typing import override
from src.sprites import Animation

class Player(Entity):
    speed: float = 4.0 * GameSettings.TILE_SIZE
    game_manager: GameManager

    def __init__(self, x: float, y: float, game_manager: GameManager) -> None:
        super().__init__(x, y, game_manager)
        self.anim = Animation(
            "character/ow3.png", ["down", "left", "right", "up"], 4,
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        )
        self.auto_moving: bool = False  # controlled by navigation

    @override
    def update(self, dt: float) -> None:
        dis = Position(0, 0)
        '''
        [TODO HACKATHON 2]
        Calculate the distance change, and then normalize the distance
        '''
        if input_manager.key_down(pg.K_LEFT) or input_manager.key_down(pg.K_a):
            dis.x -= 1
        if input_manager.key_down(pg.K_RIGHT) or input_manager.key_down(pg.K_d):
            dis.x += 1
        if input_manager.key_down(pg.K_UP) or input_manager.key_down(pg.K_w):
            dis.y -= 1
        if input_manager.key_down(pg.K_DOWN) or input_manager.key_down(pg.K_s):
            dis.y += 1

        # Update facing/animation based on input direction
        if dis.x > 0:
            self.direction = Direction.RIGHT
            self.anim.switch("right")
        elif dis.x < 0:
            self.direction = Direction.LEFT
            self.anim.switch("left")
        elif dis.y > 0:
            self.direction = Direction.DOWN
            self.anim.switch("down")
        elif dis.y < 0:
            self.direction = Direction.UP
            self.anim.switch("up")

        diagnola_length = math.sqrt(dis.x**2 + dis.y**2)
        is_moving = diagnola_length > 0
        if is_moving:
            dis.x /= diagnola_length
            dis.y /= diagnola_length

        # Speed boost on ice tiles (1.5x)
        player_rect = pg.Rect(self.position.x, self.position.y, GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        on_ice = self.game_manager.current_map.is_on_ice(player_rect)
        speed_multiplier = 1.5 if on_ice else 1.0

        if is_moving:
            self.position.x += dis.x * self.speed * speed_multiplier * dt
            if self.game_manager.check_collision(pg.Rect(self.position.x, self.position.y, GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)):
                self.position.x = Entity._snap_to_grid(self.position.x)
            self.position.y += dis.y * self.speed * speed_multiplier * dt
            if(self.game_manager.current_map.check_collision(pg.Rect(self.position.x, self.position.y, GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))):
                self.position.y = Entity._snap_to_grid(self.position.y)
        '''
        [TODO HACKATHON 4]
        Check if there is collision, if so try to make the movement smooth
        Hint #1 : use entity.py _snap_to_grid function or create a similar function
        Hint #2 : Beware of glitchy teleportation, you must do
                    1. Update X
                    2. If collide, snap to grid
                    3. Update Y
                    4. If collide, snap to grid
                  instead of update both x, y, then snap to grid
        self.position = ...
        '''
        
        # Check teleportation
        player_rect = pg.Rect(self.position.x, self.position.y, GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        tp = self.game_manager.current_map.check_teleport(player_rect)
        if tp:
            dest = tp.destination
            spawn_pos = tp.spawn_pos
            self.game_manager.switch_map(dest, spawn_pos)
                
        super().update(dt)
        self.anim.update_pos(self.position)
        # Only update animation if player is actually moving
        if is_moving or self.auto_moving:
            self.anim.update(dt)
        else:
            self.anim.accumulator = 0  # Hold first frame when idle

    @override
    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        self.anim.draw(screen, camera)
        if GameSettings.DRAW_HITBOXES:
            self.anim.draw_hitbox(screen, camera)
        
    @override
    def to_dict(self) -> dict[str, object]:
        return super().to_dict()
    
    @classmethod
    @override
    def from_dict(cls, data: dict[str, object], game_manager: GameManager) -> Player:
        return cls(data["x"] * GameSettings.TILE_SIZE, data["y"] * GameSettings.TILE_SIZE, game_manager)

