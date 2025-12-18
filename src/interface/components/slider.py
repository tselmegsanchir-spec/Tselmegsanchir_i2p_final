#slider
import pygame as pg
from typing import Callable 

class Slider:
    def __init__(self, x: int, y:int, width: int, height: int,
                 min_val:float, max_val: float,
                 initial_val:float,
                 callback: Callable[[float], None],
                 knob_image_path: str):
        self.min_val = min_val
        self.max_val = max_val
        self.callback = callback
        
        self.track_rect = pg.Rect(x, y, width, height)

        self.track_rect.centery = y
        self.track_color = (100, 100 ,100)

        self.dragging = False
        self.hovering = False
        self._current_value = initial_val

        try:
            self.knob_image = pg.image.load(knob_image_path).convert_alpha()
        except pg.error as e:
            print(f"Error loading knob image: {knob_image_path}")
            print(e)
        knob_size = height + 20
        self.knob_image = pg.transform.scale(self.knob_image,(knob_size, knob_size))    
        self.knob_rect = self.knob_image.get_rect()

        self.knob_x = self.track_rect.x + (self.track_rect.width * (self.current_value -self.min_val / self.max_val - self.min_val))
        self.knob_rect.center = (self.knob_x, self.track_rect.centery)

    @property
    def current_value(self) -> float:
        return self._current_value
    @current_value.setter
    def current_value(self, value: float ) -> None:
        if value < self.min_val : value = self.min_val
        if value > self.max_val : value = self.max_val

        if self._current_value != value:
            self._current_value = value
            self.knob_x = self.track_rect.x + (self.track_rect.width * ((value-self.min_val)/(self.max_val-self.min_val)))
            self.knob_rect.center = (self.knob_x, self.track_rect.centery)

            if self.callback:
                self.callback(self._current_value)

    def update(self, dt :float) -> None:
        mouse_position = pg.mouse.get_pos()
        mouse_pressed = pg.mouse.get_pressed()
    
        self.hovering = self.knob_rect.collidepoint(mouse_position)
        if mouse_pressed[0]:
            if self.hovering or self.dragging:
                self.dragging = True
                mouse_x = max(self.track_rect.x, min(mouse_position[0], self.track_rect.right))
                val_ratio = (mouse_x- self.track_rect.x)/ self.track_rect.width
                self.current_value = self.min_val + val_ratio * (self.max_val - self.min_val)

            elif self.track_rect.collidepoint(mouse_position):
                mouse_x = max (self.track_rect.x , min(mouse_position[0], self.track_rect.right))
                val_ratio = (mouse_x- self.track_rect.x)/ self.track_rect.width
                self.current_value = self.min_val + val_ratio * (self.max_val-self.min_val)

        else:
                self.dragging = False
    def draw (self, screen: pg.Surface) -> None:
        pg.draw.rect( screen , self.track_color, self.track_rect, border_radius = self.track_rect.height//2) 
        screen.blit(self.knob_image, self.knob_rect)