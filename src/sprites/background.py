import os
import pygame as pg

from .sprite import Sprite
from src.utils import GameSettings
from src.core.services import resource_manager


class BackgroundSprite(Sprite):
    """Static background."""

    def __init__(self, image_path: str):
        super().__init__(image_path, (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        
    def draw(self, screen: pg.Surface):
        screen.blit(self.image, (0, 0))


class AnimatedBackground:
    """
    Simple animated background that cycles through image frames in a folder.
    Place frames under assets/images/<frames_dir>, e.g. assets/images/backgrounds/snow/frame_01.png.
    """
    def __init__(self, frames_dir: str, fps: float = 8.0):
        """
        frames_dir: path relative to assets/images (e.g. 'backgrounds/snow')
        fps: frames per second for the animation
        """
        base_dir = os.path.join("assets", "images", frames_dir)
        frame_files = sorted(
            [f for f in os.listdir(base_dir) if f.lower().endswith((".png", ".jpg", ".jpeg"))]
        )
        if not frame_files:
            raise FileNotFoundError(f"No frames found in {base_dir}")

        self.frames: list[pg.Surface] = []
        for fname in frame_files:
            rel_path = os.path.join(frames_dir, fname).replace("\\", "/")
            img = resource_manager.get_image(rel_path)
            img = pg.transform.scale(img, (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
            self.frames.append(img)

        self.frame_time = 1.0 / fps if fps > 0 else 0.125
        self.accumulator = 0.0
        self.index = 0

    def update(self, dt: float) -> None:
        self.accumulator += dt
        while self.accumulator >= self.frame_time:
            self.accumulator -= self.frame_time
            self.index = (self.index + 1) % len(self.frames)

    def draw(self, screen: pg.Surface) -> None:
        screen.blit(self.frames[self.index], (0, 0))
        
