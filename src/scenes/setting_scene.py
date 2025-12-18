'''
[TODO HACKATHON 5]
Try to mimic the menu_scene.py or game_scene.py to create this new scene
'''

import pygame as pg

from src.utils import GameSettings
from src.sprites import BackgroundSprite
from src.scenes.scene import Scene
from src.interface.components import Button, Checkbox
from src.core.services import scene_manager, sound_manager, input_manager
from typing import override
from src.interface.components.slider import Slider

class SettingScene(Scene):
    # Background Image
    background: BackgroundSprite
    # Buttons
    back_button: Button
    mute_checkbox: Checkbox
    overlay_x_button :Button
    #slider
    volume_slider : Slider

    def update_volume_text(self, volume: float):
        percentage = int(volume * 100)
        text_content = f"Volume: {percentage}%"
        self.volume_text_surf = self.ui_font.render(text_content, True, (255, 255, 255))
        
        self.volume_text_rect = self.volume_text_surf.get_rect()
        self.volume_text_rect.left = self.mute_checkbox.hitbox.right + 200
        self.volume_text_rect.centery = self.mute_checkbox.hitbox.centery

    def on_volume_change(self, volume: float):
        sound_manager.set_volume(volume) 
        self.update_volume_text(volume)

    def update_mute_text(self, is_muted: bool):
        # 1. Choose the text based on the state
        if is_muted:
            text_content = "Muted"
            color = (200, 50, 50) # Red-ish for Muted
        else:
            text_content = "Unmuted" 
            color = (255, 255, 255) # White for Unmuted
            
        # 2. Render the text
        self.mute_text_surf = self.ui_font.render(text_content, True, color)
        
        # 3. Position it (Must do this every time because text width changes)
        self.mute_text_rect = self.mute_text_surf.get_rect()
        self.mute_text_rect.left = self.mute_checkbox.hitbox.right + 20
        self.mute_text_rect.centery = self.mute_checkbox.hitbox.centery
    def __init__(self):
        super().__init__()
        self.background = BackgroundSprite("backgrounds/background1.png")
        
        overlay_width = 700
        overlay_height = 400
        overlay_x = (GameSettings.SCREEN_WIDTH - overlay_width) // 2
        overlay_y = (GameSettings.SCREEN_HEIGHT - overlay_height) // 2

        checkbox_x = overlay_x + 50
        checkbox_y = overlay_y + 50

        self.mute_checkbox = Checkbox(
            "UI/raw/UI_Flat_ToggleOff01a.png","UI/raw/UI_Flat_ToggleOn01a.png",   
            checkbox_x, checkbox_y, 50, 50,                             
            lambda checked: self.toggle_audio_mute(checked) 
        )
        self.ui_font = pg.font.Font(None, 40)
        
        # 2. Set the initial text (Assume unmuted at start)
        self.update_mute_text(False)

        slider_x = overlay_x + 50 
        slider_y = checkbox_y + 80
        slider_width = 600
        slider_height = 10
        
        initial_vol = pg.mixer.music.get_volume()
        self.volume_slider = Slider(
            slider_x, slider_y, slider_width, slider_height,
            min_val =0.0, max_val= 1.0,
            initial_val = initial_vol, 
            callback = lambda vol: self.on_volume_change(vol),
            knob_image_path="assets/images/UI/raw/UI_Flat_Button02a_1.png"
        )
        self.update_volume_text(initial_vol)

        x_button_x = overlay_width+ overlay_x- 90 
        x_button_y = overlay_y + overlay_height -390 

        self.overlay_x_button = Button(
            "UI/button_x.png", "UI/button_x_hover.png",
            x_button_x, x_button_y, 75, 75,
            lambda: scene_manager.change_scene("menu")
        )
        back_button_x = overlay_x + (overlay_width // 2) - 50  # Center - (width/2)
        back_button_y = overlay_y + overlay_height - 120       # Bottom - (height + padding)
        
        self.back_button = Button(
            "UI/button_back.png", "UI/button_back_hover.png",
            back_button_x, back_button_y, 100, 100,
            lambda: scene_manager.change_scene("menu")
        )

    def toggle_audio_mute(self, checked: bool) -> None:
        if checked:     
            sound_manager.mute()  
        else:
            sound_manager.unmute()
        self.update_mute_text(checked)
        
    @override
    def enter(self) -> None:
        sound_manager.play_bgm("RBY 101 Opening (Part 1).ogg")
        pass

    @override
    def exit(self) -> None:
        pass

    @override
    def update(self, dt: float) -> None:
        if input_manager.key_pressed(pg.K_SPACE):
            scene_manager.change_scene("menu")
            return
        
        self.back_button.update(dt) 
        self.overlay_x_button.update(dt)
        self.mute_checkbox.update(dt)
        self.volume_slider.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        self.background.draw(screen)

        dark_surface = pg.Surface((GameSettings.SCREEN_WIDTH,GameSettings.SCREEN_HEIGHT))
        dark_surface.set_alpha(120)
        dark_surface.fill((0, 0, 0))
        screen.blit(dark_surface,(0,0))

        overlay_width = 700
        overlay_height = 400
        overlay_x = (GameSettings.SCREEN_WIDTH - overlay_width)//2
        overlay_y = (GameSettings.SCREEN_HEIGHT - overlay_height)//2
        overlay_rect = pg.Rect(overlay_x, overlay_y ,overlay_width,overlay_height)
        pg.draw.rect(screen,(255, 165, 0), overlay_rect)
        pg.draw.rect(screen,(158, 101, 0), overlay_rect,15)
        
        self.mute_checkbox.draw(screen) 
        self.back_button.draw(screen)
        self.overlay_x_button.draw(screen)
        self.volume_slider.draw(screen)
        screen.blit(self.mute_text_surf, self.mute_text_rect)
        screen.blit(self.volume_text_surf, self.volume_text_rect)