# This scene is for catching Pokemon
import pygame as pg
import random

from src.utils import GameSettings, Logger
from src.sprites import BackgroundSprite
from src.scenes.scene import Scene
from src.interface.components import Button
from src.core.services import scene_manager, sound_manager, input_manager, resource_manager
from src.core import GameManager
from typing import override

class CatchPokemonScene(Scene):
    # Maximum number of monsters allowed in bag
    MAX_MONSTERS = 6
    
    # Background Image
    background: BackgroundSprite
    # Buttons
    catch_button: Button
    leave_button : Button
    
    # Pokemon data
    game_manager: GameManager
    random_pokemon: dict  # The randomly selected Pokemon to catch
    
    # Error message state
    show_limit_error: bool = False  # Show error message when limit is reached
    
    # Available Pokemon pool (you can expand this list)
    # Each monster now carries element, attack, defense, and evolution metadata.
    available_pokemon = [
        {
            "name": "Pikachu",
            "element": "Water",
            "hp": 100,
            "max_hp": 100,
            "level": 5,
            "attack": 12,
            "defense": 6,
            "damage": 12,  # Legacy support
            "stage": 1,
            "sprite_path": "menu_sprites/menusprite1.png",
            "evolution": {
                "name": "Raichu",
                "sprite_path": "menu_sprites/menusprite11.png",
                "hp_increase": 25,
                "attack_increase": 6,
                "defense_increase": 5,
                "level_requirement": 10,
            },
        },
        {
            "name": "Charizard",
            "element": "Fire",
            "hp": 120,
            "max_hp": 120,
            "level": 5,
            "attack": 14,
            "defense": 8,
            "damage": 14,
            "stage": 1,
            "sprite_path": "menu_sprites/menusprite2.png",
            "evolution": {
                "name": "Mega Charizard",
                "sprite_path": "menu_sprites/menusprite12.png",
                "hp_increase": 30,
                "attack_increase": 8,
                "defense_increase": 6,
                "level_requirement": 12,
            },
        },
        {
            "name": "Blastoise",
            "element": "Water",
            "hp": 110,
            "max_hp": 110,
            "level": 5,
            "attack": 13,
            "defense": 10,
            "damage": 13,
            "stage": 1,
            "sprite_path": "menu_sprites/menusprite3.png",
            "evolution": {
                "name": "Mega Blastoise",
                "sprite_path": "menu_sprites/menusprite13.png",
                "hp_increase": 28,
                "attack_increase": 7,
                "defense_increase": 7,
                "level_requirement": 12,
            },
        },
        {
            "name": "Venusaur",
            "element": "Grass",
            "hp": 105,
            "max_hp": 105,
            "level": 5,
            "attack": 12,
            "defense": 9,
            "damage": 12,
            "stage": 1,
            "sprite_path": "menu_sprites/menusprite4.png",
            "evolution": {
                "name": "Mega Venusaur",
                "sprite_path": "menu_sprites/menusprite14.png",
                "hp_increase": 26,
                "attack_increase": 6,
                "defense_increase": 8,
                "level_requirement": 11,
            },
        },
        {
            "name": "Gengar",
            "element": "Neutral",
            "hp": 95,
            "max_hp": 95,
            "level": 5,
            "attack": 13,
            "defense": 7,
            "damage": 13,
            "stage": 1,
            "sprite_path": "menu_sprites/menusprite5.png",
            "evolution": {
                "name": "Mega Gengar",
                "sprite_path": "menu_sprites/menusprite15.png",
                "hp_increase": 20,
                "attack_increase": 7,
                "defense_increase": 6,
                "level_requirement": 11,
            },
        },
        {
            "name": "Dragonite",
            "element": "Neutral",
            "hp": 130,
            "max_hp": 130,
            "level": 5,
            "attack": 15,
            "defense": 11,
            "damage": 15,
            "stage": 1,
            "sprite_path": "menu_sprites/menusprite6.png",
            "evolution": {
                "name": "Dragonite Prime",
                "sprite_path": "menu_sprites/menusprite16.png",
                "hp_increase": 32,
                "attack_increase": 9,
                "defense_increase": 8,
                "level_requirement": 14,
            },
        },
        {
            "name": "Snorlax",
            "element": "Neutral",
            "hp": 140,
            "max_hp": 140,
            "level": 5,
            "attack": 11,
            "defense": 12,
            "damage": 11,
            "stage": 1,
            "sprite_path": "menu_sprites/menusprite7.png",
            "evolution": None,
        },
        {
            "name": "Lucario",
            "element": "Neutral",
            "hp": 100,
            "max_hp": 100,
            "level": 5,
            "attack": 14,
            "defense": 9,
            "damage": 14,
            "stage": 1,
            "sprite_path": "menu_sprites/menusprite8.png",
            "evolution": None,
        },
        {
            "name": "Garchomp",
            "element": "Neutral",
            "hp": 125,
            "max_hp": 125,
            "level": 5,
            "attack": 15,
            "defense": 10,
            "damage": 15,
            "stage": 1,
            "sprite_path": "menu_sprites/menusprite9.png",
            "evolution": None,
        },
        {
            "name": "Mewtwo",
            "element": "Neutral",
            "hp": 110,
            "max_hp": 110,
            "level": 5,
            "attack": 16,
            "defense": 9,
            "damage": 16,
            "stage": 1,
            "sprite_path": "menu_sprites/menusprite10.png",
            "evolution": None,
        },
    ]
    
    def __init__(self):
        super().__init__()
        self.background = BackgroundSprite("backgrounds/background1.png")
        
        # Load game manager
        manager = GameManager.load("saves/game0.json")
        if manager:
            self.game_manager = manager
        
        # Select a random Pokemon
        self.random_pokemon = random.choice(self.available_pokemon).copy()
        
        # Fonts
        self.title_font = resource_manager.get_font("Minecraft.ttf", 50)
        self.info_font = resource_manager.get_font("Minecraft.ttf", 30)
        
        # Button positions - bottom of screen
        button_y = GameSettings.SCREEN_HEIGHT - 150
        button_width = 150
        button_height = 60
        button_spacing = 50
        
        # Center buttons horizontally
        total_width = (button_width * 2) + button_spacing
        start_x = (GameSettings.SCREEN_WIDTH - total_width) // 2
        
        # Catch button (left)
        self.catch_button = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            start_x, button_y,
            button_width, button_height,
            lambda: self.catch_pokemon()
        )
        
        # Leave button (right)
        self.leave_button = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            start_x + button_width + button_spacing, button_y,
            button_width, button_height,
            lambda: self.leave_pokemon()
        )
    
    def catch_pokemon(self):
        """Add the Pokemon to the player's bag and return to game"""
        if not self.game_manager or not self.game_manager.bag:
            Logger.error("Cannot catch Pokemon: GameManager or Bag not available")
            scene_manager.change_scene("game")
            return
        
        # Check if bag is full - use the actual game scene's bag
        game_scene_bag = scene_manager._scenes["game"].game_manager.bag
        current_monster_count = len(game_scene_bag.monsters)
        if current_monster_count >= self.MAX_MONSTERS:
            # Show error message
            self.show_limit_error = True
            Logger.warning(f"Bag is full! Cannot catch more than {self.MAX_MONSTERS} monsters.")
            return
        
        # Add Pokemon to bag
        game_scene_bag.monsters.append(self.random_pokemon.copy())
        Logger.info(f"Caught {self.random_pokemon['name']}!")
        # Save the game
        self.game_manager.save("saves/game0.json")
        # Return to game scene
        scene_manager.change_scene("game")
    
    def leave_pokemon(self):
        """Leave without catching and return to game"""
        Logger.info("Left the Pokemon")
        scene_manager.change_scene("game")
    
    @override
    def enter(self) -> None:
        Logger.info("Entering Catch Pokemon Scene")
        # Reset error message
        self.show_limit_error = False
        # Select a new random Pokemon each time we enter
        self.random_pokemon = random.choice(self.available_pokemon).copy()
        # Load game manager
        manager = GameManager.load("saves/game0.json")
        if manager:
            self.game_manager = manager
            # Check if bag is already full when entering
            if self.game_manager.bag and len(self.game_manager.bag.monsters) >= self.MAX_MONSTERS:
                Logger.info("Bag is already full when entering catch scene")
    
    @override
    def exit(self) -> None:
        Logger.info("Exiting Catch Pokemon Scene")
        pass
    
    @override
    def update(self, dt: float) -> None:
        # Close error message with ESC key
        if self.show_limit_error and input_manager.key_pressed(pg.K_ESCAPE):
            self.show_limit_error = False
        
        # Update buttons (only if error is not showing, or allow leave button)
        if not self.show_limit_error:
            self.catch_button.update(dt)
        self.leave_button.update(dt)  # Always allow leave button

        self.game_manager.bag.update(dt)
    
    def load_sprite(self, path: str, size: int) -> pg.Surface:
        """Helper method to load and scale a sprite image"""
        image = pg.image.load(f"assets/images/{path}").convert_alpha()
        return pg.transform.scale(image, (size, size))
    
    @override
    def draw(self, screen: pg.Surface) -> None:
        # Draw background
        self.background.draw(screen)
        
        # Draw "Pick it or leave" text at the top
        title_text = self.title_font.render("Catch it or leave", True, (255, 255, 255))
        title_rect = title_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, 100))
        screen.blit(title_text, title_rect)
        
        # Draw Pokemon sprite in the middle of the screen
        sprite_size = 300  # Large sprite size
        sprite_x = (GameSettings.SCREEN_WIDTH - sprite_size) // 2
        sprite_y = (GameSettings.SCREEN_HEIGHT - sprite_size) // 2 - 50  # Slightly above center
        
        pokemon_sprite = self.load_sprite(self.random_pokemon["sprite_path"], sprite_size)
        screen.blit(pokemon_sprite, (sprite_x, sprite_y))
        
        # Draw Pokemon name below the sprite
        name_text = self.info_font.render(self.random_pokemon["name"], True, (255, 255, 255))
        name_rect = name_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, sprite_y + sprite_size + 30))
        screen.blit(name_text, name_rect)
        
        # Draw Pokemon info (Level, HP)
        level_text = self.info_font.render(f"Level: {self.random_pokemon['level']}", True, (26, 0, 255))
        level_rect = level_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, sprite_y + sprite_size + 60))
        screen.blit(level_text, level_rect)
        
        # Check if bag is full to disable catch button visually
        is_bag_full = False
        if self.game_manager and self.game_manager.bag:
            is_bag_full = len(self.game_manager.bag.monsters) >= self.MAX_MONSTERS
        
        # Draw buttons
        self.catch_button.draw(screen)
        self.leave_button.draw(screen)
        
        # Draw button text labels
        # Catch button text (grayed out if bag is full)
        catch_text_color = (100, 100, 100) if is_bag_full else (0, 0, 0)
        catch_text = self.info_font.render("Catch", True, catch_text_color)
        catch_text_x = self.catch_button.hitbox.x + (self.catch_button.hitbox.width - catch_text.get_width()) // 2
        catch_text_y = self.catch_button.hitbox.y + (self.catch_button.hitbox.height - catch_text.get_height()) // 2
        screen.blit(catch_text, (catch_text_x, catch_text_y))
        
        # Leave button text
        leave_text = self.info_font.render("Leave", True, (0, 0, 0))
        leave_text_x = self.leave_button.hitbox.x + (self.leave_button.hitbox.width - leave_text.get_width()) // 2
        leave_text_y = self.leave_button.hitbox.y + (self.leave_button.hitbox.height - leave_text.get_height()) // 2
        screen.blit(leave_text, (leave_text_x, leave_text_y))
        
        # Draw error message if limit is reached
        if self.show_limit_error:
            # Draw semi-transparent overlay
            error_overlay = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
            error_overlay.set_alpha(150)
            error_overlay.fill((0, 0, 0))
            screen.blit(error_overlay, (0, 0))
            
            # Draw error message
            error_text = self.title_font.render("Your limit is reached!", True, (255, 0, 0))
            error_rect = error_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 - 30))
            screen.blit(error_text, error_rect)
            
            # Draw additional message
            detail_text = self.info_font.render(f"Cannot catch more than {self.MAX_MONSTERS} monsters", True, (255, 255, 255))
            detail_rect = detail_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 + 20))
            screen.blit(detail_text, detail_rect)
            
            # Draw instruction to close
            close_text = self.info_font.render("Click Leave or press ESC to continue", True, (200, 200, 200))
            close_rect = close_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 + 60))
            screen.blit(close_text, close_rect)
