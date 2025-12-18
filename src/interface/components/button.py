from __future__ import annotations
import pygame as pg

from src.sprites import Sprite
from src.core.services import input_manager
from src.utils import Logger
from typing import Callable, override
from .component import UIComponent

class Checkbox(UIComponent):
    img_checkbox: Sprite
    img_unchecked: Sprite
    img_checked: Sprite 
    hitbox:pg.Rect
    checked: bool
    on_toggle: Callable[[bool], None] | None  # ene ni function baij bolno bhgui ch baij bolno gesen ug
    def __init__(
        self,
        img_unchecked_path :str,
        img_checked_path: str,
        x: int, y : int, width: int, height: int,
        on_toggle : Callable[[bool],None] | None = None #default ni none bainaa gesen ug
    ):
        self.img_unchecked = Sprite(img_unchecked_path,(width, height))
        self.img_checked = Sprite(img_checked_path,(width, height))
        self.hitbox = pg.Rect(x, y, width, height)
        self.checked = False 
        self.img_checkbox = self.img_unchecked
        self.on_toggle= on_toggle
    @override
    def update(self, dt:float) -> None:
        if self.hitbox.collidepoint(input_manager.mouse_pos):
            if input_manager.mouse_pressed(1):
                self.checked= not self.checked
                if self.checked:
                    self.img_checkbox = self.img_checked
                else:
                    self.img_checkbox = self.img_unchecked
                if self.on_toggle is not None:
                    self.on_toggle(self.checked)
    
    @override
    def draw(self, screen: pg.Surface) -> None:
        screen.blit(self.img_checkbox.image, self.hitbox)
        
class Button(UIComponent):
    img_button: Sprite
    img_button_default: Sprite
    img_button_hover: Sprite
    hitbox: pg.Rect
    on_click: Callable[[], None] | None

    def __init__(
        self,
        img_path: str, img_hovered_path:str,
        x: int, y: int, width: int, height: int,
        on_click: Callable[[], None] | None = None
    ):
        self.img_button_default = Sprite(img_path, (width, height))
        self.hitbox = pg.Rect(x, y, width, height)
        """[TODO HACKATHON 1]
        Initialize the properties"""
        
        self.img_button_hover = Sprite(img_hovered_path, (width, height))
        self.img_button = self.img_button_default       #> This is a reference for which image to render
        self.on_click = on_click

    @override
    def update(self, dt: float) -> None:
        '''
        [TODO HACKATHON 1]
        Check if the mouse cursor is colliding with the button,
        1. If collide, draw the hover image
        2. If collide & clicked, call the on_click function
        '''
        if self.hitbox.collidepoint(input_manager.mouse_pos):
            if input_manager.mouse_pressed(1) and self.on_click is not None:
                self.on_click()
            else:
                self.img_button = self.img_button_hover
        else:
            self.img_button = self.img_button_default
    
    @override
    def draw(self, screen: pg.Surface) -> None:
        '''
        [TODO HACKATHON 1]
        You might want to change this too
        '''
        _ = screen.blit(self.img_button.image, self.hitbox)


def main():
    import sys
    import os
    
    pg.init()

    WIDTH, HEIGHT = 800, 800
    screen = pg.display.set_mode((WIDTH, HEIGHT))
    pg.display.set_caption("Button Test")
    clock = pg.time.Clock()
    
    bg_color = (0, 0, 0)
    def on_button_click():
        nonlocal bg_color
        if bg_color == (0, 0, 0):
            bg_color = (255, 255, 255)
        else:
            bg_color = (0, 0, 0)
        
    button = Button(
        img_path="UI/button_play.png",
        img_hovered_path="UI/button_play_hover.png",
        x=WIDTH // 2 - 50,
        y=HEIGHT // 2 - 50,
        width=100,
        height=100,
        on_click=on_button_click
    )
    
    running = True
    dt = 0
    
    while running:
        for event in pg.event.get():
            if event.type == pg.QUIT:
                running = False
            input_manager.handle_events(event)
        
        dt = clock.tick(60) / 1000.0
        button.update(dt)
        
        input_manager.reset()
        
        _ = screen.fill(bg_color)
        
        button.draw(screen)
        
        pg.display.flip()
    
    pg.quit()


if __name__ == "__main__":
    main()
