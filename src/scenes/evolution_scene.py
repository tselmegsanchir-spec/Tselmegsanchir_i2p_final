import pygame as pg
from typing import override

from src.scenes.scene import Scene
from src.core import GameManager
from src.utils import Logger, GameSettings
from src.core.services import scene_manager, sound_manager, input_manager, resource_manager
from src.interface.components import Button

class ConversationScene(Scene):
    game_manager: GameManager
    
    def __init__(self):
        super().__init__()
        game_scene = scene_manager._scenes.get("game")
        if game_scene and getattr(game_scene, "game_manager", None):
            self.game_manager = game_scene.game_manager
        else:
            self.game_manager = GameManager.load("saves/game0.json")

        self.font = resource_manager.get_font("Minecraft.ttf", 32)
        self.stage = 0  # 0: first message, 1: second message with buttons, 2: pokemon selection
        self.dialogues = [
            "Everything in this world can be solved by money.",
            "You can give me 500 coins to evolve one of your pokemon.",
        ]
        self.message_surface = None

        button_width = 180
        button_height = 50
        button_y = GameSettings.SCREEN_HEIGHT - 60
        
        self.accept_button = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            (GameSettings.SCREEN_WIDTH // 2) - button_width - 20, button_y,
            button_width, button_height,
            lambda: self.accept()
        )
        
        self.leave_button = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            (GameSettings.SCREEN_WIDTH // 2) + 20, button_y,
            button_width, button_height,
            lambda: self.leave()
        )
        self.button_font = resource_manager.get_font("Minecraft.ttf", 36)
        
        # Pokemon selection stage variables
        self.evolvable_pokemons = []  # List of (index, monster_data) tuples
        self.back_button = None
        self.small_font = resource_manager.get_font("Minecraft.ttf", 24)
        self.title_font = resource_manager.get_font("Minecraft.ttf", 40)
        self._just_entered_selection = False  # Flag to prevent immediate clicks after entering selection

    def accept(self):
        Logger.info("Player accepts the evolution offer.")
        # Check for coins
        if self.game_manager.bag.coins < 500:
            Logger.warning("Not enough coins!")
            self.dialogues[1] = "You don't have enough coins! Come back later."
            self.stage = 0
            return

        # Get list of evolvable pokemons
        self._get_evolvable_pokemons()
        
        if len(self.evolvable_pokemons) == 0:
            Logger.warning("No pokemon found that can be evolved.")
            self.dialogues[1] = "None of your pokemon can be evolved."
            self.stage = 0
            return
        
        # Go to pokemon selection stage
        self.stage = 2
        self._just_entered_selection = True  # Set flag to prevent immediate clicks
        
        # Initialize back button for pokemon selection (positioned at left bottom)
        button_width = 180
        button_height = 50
        button_x = 20  # Left padding
        button_y = GameSettings.SCREEN_HEIGHT - button_height - 20  # Bottom padding
        self.back_button = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            button_x, button_y,
            button_width, button_height,
            lambda: self.back_to_dialog()
        )
    
    def _get_evolvable_pokemons(self):
        """Get list of pokemons that can evolve (not at max level)."""
        from src.data.evolution_chains import get_evolution_data
        self.evolvable_pokemons = []
        
        for i, monster in enumerate(self.game_manager.bag.monsters):
            sprite_path = monster.get("sprite_path", "")
            evo_data = get_evolution_data(sprite_path)
            
            # Only include pokemons that can evolve (evo_data is not None)
            if evo_data:
                self.evolvable_pokemons.append((i, monster))
    
    def back_to_dialog(self):
        """Go back to the dialog stage."""
        self.stage = 1
    
    def evolve_selected_pokemon(self, monster_index: int):
        """Evolve the selected pokemon."""
        from src.data.evolution_chains import get_evolution_data
        
        # Check coins again
        if self.game_manager.bag.coins < 500:
            Logger.warning("Not enough coins!")
            self.dialogues[1] = "You don't have enough coins! Come back later."
            self.stage = 0
            return
        
        # Remove coins
        self.game_manager.bag.remove_coins(500)
        
        # Get monster and evolution data
        monster = self.game_manager.bag.monsters[monster_index]
        sprite_path = monster.get("sprite_path", "")
        evo_data = get_evolution_data(sprite_path)
        
        if not evo_data:
            Logger.warning("This pokemon cannot evolve further.")
            self.leave()
            return
        
        # Level up if needed (like the original behavior)
        required_level = evo_data.get("level_requirement", monster.get("level", 1) + 1)
        current_level = monster.get("level", 1)
        if current_level < required_level:
            monster["level"] = required_level
            Logger.info(f"Leveled up {monster['name']} to level {required_level} to make it eligible for evolution.")
        
        # Get game scene to use its evolution method
        game_scene = scene_manager._scenes.get("game")
        if game_scene:
            game_scene._evolve_monster(monster_index)
        else:
            # Fallback: manually evolve
            if evo_data:
                # Apply evolution
                old_name = monster.get("name", "Unknown")
                monster["stage"] = monster.get("stage", 1) + 1
                monster["name"] = evo_data.get("name", old_name)
                monster["sprite_path"] = evo_data.get("next_sprite", sprite_path)
                monster["max_hp"] = monster.get("max_hp", monster.get("hp", 100)) + evo_data.get("hp_increase", 10)
                monster["hp"] = monster["max_hp"]  # Fully restore HP on evolution
                monster["attack"] = monster.get("attack", monster.get("damage", 10)) + evo_data.get("attack_increase", 5)
                monster["defense"] = monster.get("defense", 0) + evo_data.get("defense_increase", 3)
        
        evolved_monster_data = self.game_manager.bag.monsters[monster_index]
        self.game_manager.save("saves/game0.json")
        
        # Pass monster data to the result scene
        result_scene = scene_manager._scenes.get("evolution_result")
        if result_scene:
            result_scene.set_evolved_monster(evolved_monster_data)
            scene_manager.change_scene("evolution_result")
        else:
            self.leave()
    
    def load_sprite(self, path: str, size: int) -> pg.Surface:
        """Load and scale a pokemon sprite."""
        try:
            image = pg.image.load(f"assets/images/{path}").convert_alpha()
            return pg.transform.scale(image, (size, size))
        except:
            # Fallback: return a blank surface
            return pg.Surface((size, size))

    def leave(self):
        Logger.info("Player leaves the conversation.")
        scene_manager.change_scene("game")

    @override
    def enter(self) -> None:
        self.stage = 0
        self.dialogues[1] = "You can give me 500 coins to evolve one of your pokemon." # Reset message
        self.evolvable_pokemons = []
        self._just_entered_selection = False

    @override
    def update(self, dt: float) -> None:
        if self.stage == 0 and input_manager.key_pressed(pg.K_RETURN):
            self.stage = 1
        
        if self.stage == 1:
            self.accept_button.update(dt)
            self.leave_button.update(dt)
        
        if self.stage == 2:
            # Pokemon selection stage
            if self.back_button:
                self.back_button.update(dt)
            
            # Handle pokemon selection clicks (but not on the frame we just entered)
            if not self._just_entered_selection and input_manager.mouse_pressed(1):
                mouse_pos = input_manager.mouse_pos
                # Check if clicked on a pokemon
                for i, (monster_index, monster) in enumerate(self.evolvable_pokemons):
                    # Calculate pokemon card position
                    cards_per_row = 3
                    card_width = 200
                    card_height = 250
                    padding = 20
                    start_x = (GameSettings.SCREEN_WIDTH - (cards_per_row * (card_width + padding))) // 2
                    start_y = 200
                    
                    row = i // cards_per_row
                    col = i % cards_per_row
                    card_x = start_x + col * (card_width + padding)
                    card_y = start_y + row * (card_height + padding)
                    
                    card_rect = pg.Rect(card_x, card_y, card_width, card_height)
                    if card_rect.collidepoint(mouse_pos):
                        self.evolve_selected_pokemon(monster_index)
                        return
                
                # Check if clicked on back button
                if self.back_button and self.back_button.hitbox.collidepoint(mouse_pos):
                    self.back_to_dialog()
            
            # Clear the flag after processing this update cycle
            if self._just_entered_selection:
                self._just_entered_selection = False

    @override
    def draw(self, screen: pg.Surface) -> None:
        # Draw background similar to fight scene
        bg_path = "assets/images/backgrounds/background1.png"
        try:
            background = pg.image.load(bg_path).convert()
            background = pg.transform.scale(background, (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
            screen.blit(background, (0, 0))
        except:
            screen.fill((50, 50, 50))  # Fallback color
        
        if self.stage == 2:
            # Pokemon selection stage
            self._draw_pokemon_selection(screen)
        else:
            # Dialog stages (0 and 1)
            # Draw a black box at the bottom
            box_height = 200
            box_rect = pg.Rect(0, GameSettings.SCREEN_HEIGHT - box_height, GameSettings.SCREEN_WIDTH, box_height)
            pg.draw.rect(screen, (0, 0, 0), box_rect)
            pg.draw.rect(screen, (255, 255, 255), box_rect, 3)

            # Draw text
            text_to_render = self.dialogues[self.stage]
            self.message_surface = self.font.render(text_to_render, True, (255, 255, 255))
            text_rect = self.message_surface.get_rect(center=box_rect.center)
            screen.blit(self.message_surface, text_rect)

            if self.stage == 1:
                self.accept_button.draw(screen)
                self.leave_button.draw(screen)
                
                accept_text = self.button_font.render("Accept", True, (0, 0, 0))
                leave_text = self.button_font.render("Leave", True, (0, 0, 0))
                
                accept_rect = accept_text.get_rect(center=self.accept_button.hitbox.center)
                leave_rect = leave_text.get_rect(center=self.leave_button.hitbox.center)
                
                screen.blit(accept_text, accept_rect)
                screen.blit(leave_text, leave_rect)
    
    def _draw_pokemon_selection(self, screen: pg.Surface) -> None:
        """Draw the pokemon selection screen."""
        # Title
        title_text = self.title_font.render("Select a Pokemon to Evolve", True, (255, 255, 255))
        title_rect = title_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, 80))
        screen.blit(title_text, title_rect)
        
        # Instructions
        instruction_text = self.small_font.render("Click on a Pokemon to evolve it (500 coins)", True, (200, 200, 200))
        instruction_rect = instruction_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, 130))
        screen.blit(instruction_text, instruction_rect)
        
        # Draw pokemon cards in a grid
        cards_per_row = 3
        card_width = 200
        card_height = 250
        padding = 20
        sprite_size = 120
        
        start_x = (GameSettings.SCREEN_WIDTH - (cards_per_row * (card_width + padding))) // 2
        start_y = 200
        
        for i, (monster_index, monster) in enumerate(self.evolvable_pokemons):
            row = i // cards_per_row
            col = i % cards_per_row
            card_x = start_x + col * (card_width + padding)
            card_y = start_y + row * (card_height + padding)
            
            # Card background
            card_rect = pg.Rect(card_x, card_y, card_width, card_height)
            pg.draw.rect(screen, (42, 42, 56), card_rect, border_radius=8)
            pg.draw.rect(screen, (90, 150, 210), card_rect, 2, border_radius=8)
            
            # Pokemon sprite
            sprite_x = card_x + (card_width - sprite_size) // 2
            sprite_y = card_y + 20
            pokemon_sprite = self.load_sprite(monster["sprite_path"], sprite_size)
            screen.blit(pokemon_sprite, (sprite_x, sprite_y))
            
            # Pokemon name
            name_text = self.small_font.render(monster["name"], True, (255, 255, 255))
            name_x = card_x + (card_width - name_text.get_width()) // 2
            name_y = sprite_y + sprite_size + 10
            screen.blit(name_text, (name_x, name_y))
            
            # Level
            level_text = self.small_font.render(f"Lv. {monster.get('level', 1)}", True, (200, 200, 255))
            level_x = card_x + (card_width - level_text.get_width()) // 2
            level_y = name_y + 25
            screen.blit(level_text, (level_x, level_y))
            
            # Evolution info
            from src.data.evolution_chains import get_evolution_data
            evo_data = get_evolution_data(monster["sprite_path"])
            if evo_data:
                required_level = evo_data.get("level_requirement", 1)
                current_level = monster.get("level", 1)
                if current_level >= required_level:
                    status_text = self.small_font.render("Ready!", True, (0, 255, 0))
                else:
                    status_text = self.small_font.render(f"Need Lv. {required_level}", True, (255, 200, 0))
                status_x = card_x + (card_width - status_text.get_width()) // 2
                status_y = level_y + 25
                screen.blit(status_text, (status_x, status_y))
        
        # Back button
        if self.back_button:
            self.back_button.draw(screen)
            back_text = self.button_font.render("Back", True, (0, 0, 0))
            back_rect = back_text.get_rect(center=self.back_button.hitbox.center)
            screen.blit(back_text, back_rect)

class EvolutionResultScene(Scene):
    def __init__(self):
        super().__init__()
        self.background = resource_manager.get_image("backgrounds/background1.png")
        self.background = pg.transform.scale(self.background, (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        
        self.evolved_monster = None
        self.title_font = resource_manager.get_font("Minecraft.ttf", 50)
        self.info_font = resource_manager.get_font("Minecraft.ttf", 30)

        self.ok_button = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            (GameSettings.SCREEN_WIDTH - 150) // 2, GameSettings.SCREEN_HEIGHT - 150,
            150, 60,
            lambda: scene_manager.change_scene("game")
        )

    def set_evolved_monster(self, monster_data: dict):
        self.evolved_monster = monster_data

    def load_sprite(self, path: str, size: int) -> pg.Surface:
        image = pg.image.load(f"assets/images/{path}").convert_alpha()
        return pg.transform.scale(image, (size, size))

    @override
    def update(self, dt: float) -> None:
        self.ok_button.update(dt)
        if input_manager.key_pressed(pg.K_RETURN) or input_manager.key_pressed(pg.K_ESCAPE):
            scene_manager.change_scene("game")

    @override
    def draw(self, screen: pg.Surface) -> None:
        screen.blit(self.background, (0, 0))

        if not self.evolved_monster:
            # Fallback if no monster is set
            error_text = self.title_font.render("Error: No monster data.", True, (255, 0, 0))
            error_rect = error_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2))
            screen.blit(error_text, error_rect)
            self.ok_button.draw(screen)
            return

        # Top text
        top_text = self.title_font.render("Your evolved pokemon", True, (255, 255, 255))
        top_rect = top_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, 100))
        screen.blit(top_text, top_rect)

        # Pokemon sprite
        sprite_size = 300
        sprite_x = (GameSettings.SCREEN_WIDTH - sprite_size) // 2
        sprite_y = (GameSettings.SCREEN_HEIGHT - sprite_size) // 2 - 50
        pokemon_sprite = self.load_sprite(self.evolved_monster["sprite_path"], sprite_size)
        screen.blit(pokemon_sprite, (sprite_x, sprite_y))

        # Pokemon name below sprite
        name_text = self.info_font.render(self.evolved_monster["name"], True, (255, 255, 255))
        name_rect = name_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, sprite_y + sprite_size + 30))
        screen.blit(name_text, name_rect)

        # Bottom text
        bottom_text = self.info_font.render("See you next time", True, (255, 255, 255))
        bottom_rect = bottom_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, sprite_y + sprite_size + 70))
        screen.blit(bottom_text, bottom_rect)

        # OK button
        self.ok_button.draw(screen)
        ok_text = self.info_font.render("OK", True, (0, 0, 0))
        ok_rect = ok_text.get_rect(center=self.ok_button.hitbox.center)
        screen.blit(ok_text, ok_rect)