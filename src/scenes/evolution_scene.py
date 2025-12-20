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
        self.stage = 0  # 0: first message, 1: second message with buttons
        self.dialogues = [
            "Everything in this world can be solved by money.",
            "You can give me 500 coins to evolve one of your pokemon.",
        ]
        self.message_surface = None

        button_width = 180
        button_height = 50
        button_y = GameSettings.SCREEN_HEIGHT - 100
        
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

    def accept(self):
        Logger.info("Player accepts the evolution offer.")
        # Check for coins
        if self.game_manager.bag.coins < 500:
            Logger.warning("Not enough coins!")
            self.dialogues[1] = "You don't have enough coins! Come back later."
            self.stage = 0
            return

        # Find first monster that can be evolved (by leveling up if needed)
        from src.data.evolution_chains import get_evolution_data
        evolved_monster_data = None
        evolved_index = None
        
        for i, monster in enumerate(self.game_manager.bag.monsters):
            sprite_path = monster.get("sprite_path", "")
            evo_data = get_evolution_data(sprite_path)
            
            if evo_data:
                # Check if already at required level
                required_level = evo_data.get("level_requirement", monster.get("level", 1) + 1)
                current_level = monster.get("level", 1)
                
                if current_level >= required_level:
                    # Can evolve immediately
                    evolved_index = i
                    break
                else:
                    # Level up to make it eligible
                    levels_needed = required_level - current_level
                    monster["level"] = required_level
                    evolved_index = i
                    Logger.info(f"Leveled up {monster['name']} to level {required_level} to make it eligible for evolution.")
                    break
        
        if evolved_index is not None:
            # Remove coins and evolve
            self.game_manager.bag.remove_coins(500)
            
            # Get game scene to use its evolution method
            game_scene = scene_manager._scenes.get("game")
            if game_scene:
                game_scene._evolve_monster(evolved_index)
            else:
                # Fallback: manually evolve
                monster = self.game_manager.bag.monsters[evolved_index]
                sprite_path = monster.get("sprite_path", "")
                evo_data = get_evolution_data(sprite_path)
                if evo_data:
                    monster["name"] = evo_data["name"]
                    monster["sprite_path"] = evo_data["sprite_path"]
                    monster["hp"] += evo_data.get("hp_increase", 0)
                    monster["max_hp"] += evo_data.get("hp_increase", 0)
                    monster["attack"] += evo_data.get("attack_increase", 0)
                    monster["defense"] += evo_data.get("defense_increase", 0)
                    monster["stage"] = monster.get("stage", 0) + 1
            
            evolved_monster_data = self.game_manager.bag.monsters[evolved_index]
            self.game_manager.save("saves/game0.json")
            
            # Pass monster data to the result scene
            result_scene = scene_manager._scenes.get("evolution_result")
            if result_scene:
                result_scene.set_evolved_monster(evolved_monster_data)
                scene_manager.change_scene("evolution_result")
            else:
                self.leave()
        else:
            Logger.warning("No pokemon found that can be evolved.")
            self.dialogues[1] = "None of your pokemon can be evolved."
            self.stage = 0

    def leave(self):
        Logger.info("Player leaves the conversation.")
        scene_manager.change_scene("game")

    @override
    def enter(self) -> None:
        self.stage = 0
        self.dialogues[1] = "You can give me 500 coins to evolve one of your pokemon." # Reset message

    @override
    def update(self, dt: float) -> None:
        if self.stage == 0 and input_manager.key_pressed(pg.K_RETURN):
            self.stage = 1
        
        if self.stage == 1:
            self.accept_button.update(dt)
            self.leave_button.update(dt)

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