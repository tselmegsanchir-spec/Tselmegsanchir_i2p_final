import pygame as pg

from src.utils import GameSettings
from src.sprites import BackgroundSprite
from src.sprites.background import AnimatedBackground
from src.scenes.scene import Scene
from src.interface.components import Button
from src.core.services import scene_manager, sound_manager, input_manager, resource_manager
from typing import override

class MenuScene(Scene):
    # Background Image
    background: BackgroundSprite | AnimatedBackground
    # Buttons
    play_button: Button
    setting_button : Button
    # Font for text
    title_font: pg.font.Font
    title_text_surf: pg.Surface
    title_text_rect: pg.Rect
    
    def __init__(self):
        super().__init__()
        # Use animated background if frames are available under assets/images/backgrounds/snow/
        # Otherwise, fallback to the static background.
        try:
            self.background = AnimatedBackground("backgrounds/snow", fps=6.0)
        except FileNotFoundError:
            self.background = BackgroundSprite("backgrounds/background1.png")
        
        # Load Minecraft font for title
        self.title_font = resource_manager.get_font("Minecraft.ttf", 90)
        self.title_text_surf = self.title_font.render("Happy New Year", True, (0, 0, 0))
        self.title_text_rect = self.title_text_surf.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2))

        px, py = GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT * 3 // 4
        self.play_button = Button(
            "UI/button_play.png", "UI/button_play_hover.png",
            px + 50, py, 100, 100,
            lambda: scene_manager.change_scene("game")
        )
        self.setting_button = Button(
            "UI/button_setting.png", "UI/button_setting_hover.png",
            px - 200, py, 100, 100,
            lambda: scene_manager.change_scene("setting")
        )
    @override
    def enter(self) -> None:
        sound_manager.play_bgm("videoplayback (1).mp3")
        pass

    @override
    def exit(self) -> None:
        pass

    @override
    def update(self, dt: float) -> None:
        if input_manager.key_pressed(pg.K_SPACE):
            scene_manager.change_scene("game")
            return
        self.play_button.update(dt)
        if input_manager.key_pressed(pg.K_z):
            scene_manager.change_scene("setting")
            return
        self.setting_button.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        # Animated backgrounds need update; static ones have no update
        if hasattr(self.background, "update"):
            self.background.update(1/60)  # Approx frame step for menu
        self.background.draw(screen)
        # Draw "Happy New Year" text in the middle
        screen.blit(self.title_text_surf, self.title_text_rect)
        self.play_button.draw(screen)
        self.setting_button.draw(screen)