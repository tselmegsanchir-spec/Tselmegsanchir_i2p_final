import pygame as pg
import random
import copy
from typing import override

from src.scenes.scene import Scene
from src.core import GameManager
from src.utils import Logger, GameSettings
from src.core.services import scene_manager, sound_manager, input_manager
from src.interface.components import Button
from src.core.services import resource_manager

class FightScene(Scene):
    game_manager: GameManager
    
    # UI Images
    bottom_banner: pg.Surface
    top_left_banner: pg.Surface
    top_right_banner: pg.Surface  
    
    # Action buttons (4 buttons in horizontal row)
    action_button_1: Button
    action_button_2: Button
    action_button_3: Button
    action_button_4: Button
    
    def __init__(self):
        super().__init__()
        # Always reuse the live game scene's manager so HP/items stay in sync
        game_scene = scene_manager._scenes.get("game")
        if game_scene and getattr(game_scene, "game_manager", None):
            self.game_manager = game_scene.game_manager
        else:
            manager = GameManager.load("saves/game0.json")
            if manager:
                self.game_manager = manager
        
        # Load background
        bg_path = "assets/images/backgrounds/background1.png" 
        self.background_image = pg.image.load(bg_path).convert()
        self.background_image = pg.transform.scale(
            self.background_image, 
            (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT)
        )
        
        # Load banner images
        # Bottom banner
        bottom_banner_path = "UI/raw/UI_Flat_Banner02a.png"
        bottom_banner_image = resource_manager.get_image(bottom_banner_path)
        
        # Bottom banner - scale to fit bottom of screen
        banner_height = 200  # Height for bottom banner
        banner_width = GameSettings.SCREEN_WIDTH
        self.bottom_banner = pg.transform.scale(bottom_banner_image, (banner_width, banner_height))
        
        # Top banners - load separate images for left and right
        top_banner_width = 500  # Width for top banners (increased for more info)
        top_banner_height = 190  # Height for top banners (increased for more info)
        
        # Left top banner
        left_banner_path = "UI/raw/UI_Flat_Banner04a.png"
        left_banner_image = resource_manager.get_image(left_banner_path)
        self.top_left_banner = pg.transform.scale(left_banner_image, (top_banner_width, top_banner_height))
        
        # Right top banner
        right_banner_path = "UI/raw/UI_Flat_Banner05a.png"
        right_banner_image = resource_manager.get_image(right_banner_path)
        self.top_right_banner = pg.transform.scale(right_banner_image, (top_banner_width, top_banner_height))
        
        # Calculate positions for bottom banner and buttons
        bottom_banner_y = GameSettings.SCREEN_HEIGHT - banner_height
        
        # Button settings - HORIZONTAL layout (4 buttons in a row)
        button_width = 180
        button_height = 50
        button_spacing = 15  # Space between buttons horizontally
        total_buttons_width = (button_width * 4) + (button_spacing * 3)
        
        # Start position for buttons (centered horizontally on banner, vertically centered)
        # Note: Banner edges may not be suitable for text, so center buttons
        button_start_x = (banner_width - total_buttons_width) // 2
        button_start_y = bottom_banner_y + (banner_height - button_height) // 2
        
        # Create 4 action buttons horizontally aligned
        self.action_button_1 = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            button_start_x, button_start_y,
            button_width, button_height,
            lambda: self.action_1()
        )
        
        self.action_button_2 = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            button_start_x + (button_width + button_spacing), button_start_y,
            button_width, button_height,
            lambda: self.action_2()
        )
        
        self.action_button_3 = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            button_start_x + (button_width + button_spacing) * 2, button_start_y,
            button_width, button_height,
            lambda: self.action_3()
        )
        
        self.action_button_4 = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            button_start_x + (button_width + button_spacing) * 3, button_start_y,
            button_width, button_height,
            lambda: self.action_4()
        )
        
        # Fonts for text - use Minecraft font
        self.title_font = resource_manager.get_font("Minecraft.ttf", 50)
        self.button_font = resource_manager.get_font("Minecraft.ttf", 36)
        
        # Button text labels
        self.button_texts = [
            "Fight",
            "Item",
            "Switch",
            "Run"
        ]
        
        # Welcome message timer
        self.welcome_timer: float = 0.0
        self.welcome_duration: float = 10.0  # 10 seconds
        self.show_welcome: bool = True
        self.welcome_text = self.title_font.render("Welcome to the BATTLE SCENE (Press S to skip)", True, (255, 50, 50))
        
        # Store banner positions for drawing
        self.bottom_banner_y = bottom_banner_y
        self.top_banner_width = top_banner_width
        self.top_banner_height = top_banner_height
        
        # Font for monster info (smaller than button font)
        self.monster_info_font = resource_manager.get_font("Minecraft.ttf", 24)
        self.item_menu_font = resource_manager.get_font("Minecraft.ttf", 18)  # Smaller font for item menu
        
        # Track current active monsters (first monster in bag is active by default)
        self.current_player_monster_index: int = 0
        self.current_enemy_monster_index: int = 0  # For enemy, you'll need to set this based on enemy trainer
        
        # Track if item menu or switch menu is open
        self.item_menu_open: bool = False
        self.switch_menu_open: bool = False
        self.switch_scroll_offset: int = 0
        
        # Enemy monster data (placeholder - you'll set this from enemy trainer)
        # Structure: {"name": str, "hp": int, "max_hp": int, "level": int, "damage": int, "sprite_path": str}
        self.enemy_monster: dict | None = None
        # Reference to the enemy trainer (for replacing pokemon on win)
        self.current_enemy_trainer = None
        
        # Turn-based battle system
        self.is_player_turn: bool = True  # True = player's turn, False = enemy's turn
        self.waiting_for_enemy_attack: bool = False  # Track if we're waiting for enemy to attack
        
        # Battle result messages
        self.player_won: bool = False  # True when player wins
        self.player_monster_defeated: bool = False  # True when player's monster is defeated
        
        # Attack effect animation (uses assets/images/attack/attack*.png)
        self.attack_frames = [
            pg.transform.scale(resource_manager.get_image(f"attack/attack{i}.png"), (200, 200))
            for i in range(1, 8)
        ]
        self.attack_duration = 0.6
        self.player_attack_timer: float = 0.0
        self.enemy_attack_timer: float = 0.0
        self.float_texts: list[dict] = []
        # Snapshot of player's monsters before battle (for temporary potion effects)
        self._pre_battle_monsters: list[dict] | None = None
        
        # Element relationships: Water > Fire > Grass > Water (triangle)
        # Water is strong against Fire (Water damage is stronger, Fire defense is weaker)
        # Fire is strong against Grass (Fire damage is stronger, Grass defense is weaker)
        # Grass is strong against Water (Grass damage is stronger, Water defense is weaker)
        self._element_strengths: dict[str, set[str]] = {
            "Water": {"Fire"},      # Water beats Fire
            "Fire": {"Grass"},      # Fire beats Grass
            "Grass": {"Water"},     # Grass beats Water
        }
        self._element_weaknesses: dict[str, set[str]] = {
            "Water": {"Grass"},     # Water is weak to Grass
            "Fire": {"Water"},      # Fire is weak to Water
            "Grass": {"Fire"},      # Grass is weak to Fire
        }
    
    def _normalize_monsters_for_battle(self) -> None:
        """Backfill missing fields so old saves work with new combat rules."""
        if not self.game_manager or not self.game_manager.bag:
            return
        element_lookup = {
            "Pikachu": "Water",      
            "Raichu": "Water",       
            "Charizard": "Fire",
            "Mega Charizard": "Fire",
            "Blastoise": "Water",
            "Mega Blastoise": "Water",
            "Venusaur": "Grass",
            "Mega Venusaur": "Grass",
            "Gengar": "Neutral",     
            "Mega Gengar": "Neutral", 
            "Dragonite": "Neutral",   
            "Dragonite Prime": "Neutral", 
            "Snorlax": "Neutral",     
            "Lucario": "Neutral",     
            "Garchomp": "Neutral",   
            "Mewtwo": "Neutral",      
        }
        for monster in self.game_manager.bag.monsters:
            monster.setdefault("element", element_lookup.get(monster.get("name", ""), "Neutral"))
            monster.setdefault("attack", monster.get("damage", 10))
            monster.setdefault("defense", 0)
            monster.setdefault("bonus_attack", 0)
            monster.setdefault("bonus_defense", 0)
        for item in self.game_manager.bag.items:
            if item.get("name") == "Potion":
                item["name"] = "Heal Potion"
    
    def _element_multiplier(self, attacker_element: str, defender_element: str) -> float:
        """Return a simple scalar that captures strengths and weaknesses."""
        if defender_element in self._element_strengths.get(attacker_element, set()):
            return 1.5
        if defender_element in self._element_weaknesses.get(attacker_element, set()):
            return 0.75
        return 1.0
    
    def _calculate_damage(self, attacker: dict, defender: dict) -> int:
        """Combine attack, defense, and element multipliers into a single damage number."""
        attack = attacker.get("attack", attacker.get("damage", 10)) + attacker.get("bonus_attack", 0)
        defense = defender.get("defense", 0) + defender.get("bonus_defense", 0)
        multiplier = self._element_multiplier(attacker.get("element", "Neutral"), defender.get("element", "Neutral"))
        # Basic RPG style formula with a small floor to avoid zero damage
        raw = (attack * multiplier) - defense * 0.5
        return max(1, int(raw))
    
    def _apply_item_effect(self, monster: dict, item_name: str) -> tuple[bool, int, int, int]:
        """
        Apply the specified potion to a monster.
        Returns: (applied, heal_delta, atk_delta, def_delta)
        """
        if item_name in ("Heal Potion", "Potion"):
            if monster.get("hp", 0) >= monster.get("max_hp", 0):
                Logger.info("HP is already full; Heal Potion not used.")
                return False, 0, 0, 0
            heal_amount = 40
            before = monster.get("hp", 0)
            monster["hp"] = min(monster["max_hp"], before + heal_amount)
            return True, monster["hp"] - before, 0, 0
        if item_name == "Strength Potion":
            monster["bonus_attack"] = monster.get("bonus_attack", 0) + 5
            monster["attack"] = monster.get("attack", monster.get("damage", 10))
            return True, 0, 5, 0
        if item_name == "Defense Potion":
            monster["bonus_defense"] = monster.get("bonus_defense", 0) + 4
            monster["defense"] = monster.get("defense", 0)
            return True, 0, 0, 4
        return False, 0, 0, 0
    
    def _use_battle_item(self, item_name: str) -> None:
        """Use an item from the item menu on the current player's monster."""
        if not self.game_manager or not self.game_manager.bag:
            return
        monsters = self.game_manager.bag.monsters
        if not monsters:
            return
        monster = monsters[self.current_player_monster_index]
        # Verify availability before applying effect
        for item in self.game_manager.bag.items:
            if item.get("name") == item_name and item.get("count", 0) <= 0:
                Logger.warning("You do not have enough of that item.")
                return
        applied, heal_delta, atk_delta, def_delta = self._apply_item_effect(monster, item_name)
        if not applied:
            Logger.warning(f"{item_name} has no effect.")
            return
        if self.game_manager.bag.remove_item(item_name, 1):
            Logger.info(f"Used {item_name} on {monster['name']}")
            # If we healed back above 0 HP, clear the defeat flag so the banner hides
            if monster.get("hp", 0) > 0:
                self.player_monster_defeated = False
            # Popups for effect
            if hasattr(self, "_player_sprite_pos"):
                px, py, psize = self._player_sprite_pos
                cx, cy = px + psize // 2, py - 10
                if heal_delta:
                    self._add_float_text(f"+{heal_delta} HP", (120, 255, 120), (cx, cy))
                if atk_delta:
                    self._add_float_text(f"+{atk_delta} ATK", (255, 220, 120), (cx, cy - 18))
                if def_delta:
                    self._add_float_text(f"+{def_delta} DEF", (180, 255, 180), (cx, cy - 36))
            # Using an item no longer triggers immediate enemy attack; player keeps turn context
            self.item_menu_open = False
            self.is_player_turn = True
            self.waiting_for_enemy_attack = False
            # Persist shared state so backpack and fight stay in sync
            self.game_manager.save("saves/game0.json")
        else:
            Logger.warning("You do not have enough of that item.")
    
    def action_1(self):
        """Action for button 1 - Attack"""
        # Only allow attack on player's turn
        if not self.is_player_turn:
            Logger.info("Not your turn! Wait for enemy to attack.")
            return
        
        Logger.info("Action 1: Attack")
        
        # Get current player monster
        if not self.game_manager or not self.game_manager.bag:
            return
        
        monsters = self.game_manager.bag.monsters
        if not monsters or self.current_player_monster_index >= len(monsters):
            return
        
        player_monster = monsters[self.current_player_monster_index]
        
        # Check if player monster is still alive
        if player_monster["hp"] <= 0:
            Logger.warning("Your monster is defeated! Switch to another monster.")
            return
        
        # Check if enemy monster exists
        if not self.enemy_monster:
            Logger.warning("No enemy monster to attack!")
            return
        
        # Check if enemy is already defeated
        if self.enemy_monster["hp"] <= 0:
            Logger.info("Enemy is already defeated!")
            return
        
        # Calculate damage using elements and defense
        damage = self._calculate_damage(player_monster, self.enemy_monster)  
        
        # Player attacks enemy: enemy_hp = enemy_hp - damage (clamped to 0)
        self.enemy_monster["hp"] = max(0, self.enemy_monster["hp"] - damage)
        self.player_attack_timer = self.attack_duration
        # Show damage popup on enemy
        if hasattr(self, "_enemy_sprite_pos"):
            ex, ey, esize = self._enemy_sprite_pos
            self._add_float_text(f"-{damage}", (255, 80, 80), (ex + esize // 2, ey - 10))
        
        Logger.info(f"{player_monster['name']} attacks {self.enemy_monster['name']} for {damage} damage!")
        Logger.info(f"Enemy HP: {self.enemy_monster['hp']}/{self.enemy_monster['max_hp']}")
        
        # Check if enemy is defeated
        if self.enemy_monster["hp"] <= 0:
            Logger.info(f"{self.enemy_monster['name']} is defeated!")
            self.player_won = True  # Player wins!
            self.is_player_turn = True  
            return
        
        # Switch to enemy's turn
        self.is_player_turn = False
        self.waiting_for_enemy_attack = True
        
        # Enemy attacks back immediately
        self.enemy_attack()
    
    def enemy_attack(self):
        """Enemy monster attacks player's monster"""
        if not self.enemy_monster or self.enemy_monster["hp"] <= 0:
            return
        
        # Get current player monster
        if not self.game_manager or not self.game_manager.bag:
            return
        
        monsters = self.game_manager.bag.monsters
        if not monsters or self.current_player_monster_index >= len(monsters):
            return
        
        player_monster = monsters[self.current_player_monster_index]
        
        # Check if player monster is still alive
        if player_monster["hp"] <= 0:
            Logger.info("Your monster is already defeated!")
            self.is_player_turn = True  # Return turn to player (they need to switch)
            self.waiting_for_enemy_attack = False
            return
        
        # Get damage from enemy monster (includes elements/defense)
        enemy_damage = self._calculate_damage(self.enemy_monster, player_monster)
        
        # Enemy attacks player: player_hp = player_hp - enemy_damage
        player_monster["hp"] = max(0, player_monster["hp"] - enemy_damage)
        self.enemy_attack_timer = self.attack_duration
        if hasattr(self, "_player_sprite_pos"):
            px, py, psize = self._player_sprite_pos
            self._add_float_text(f"-{enemy_damage}", (255, 80, 80), (px + psize // 2, py - 10))
        
        Logger.info(f"{self.enemy_monster['name']} attacks {player_monster['name']} for {enemy_damage} damage!")
        Logger.info(f"Your HP: {player_monster['hp']}/{player_monster['max_hp']}")
        
        # Check if player monster is defeated
        if player_monster["hp"] <= 0:
            Logger.info(f"{player_monster['name']} is defeated!")
            self.player_monster_defeated = True  
            # TODO: Handle player monster defeat (switch to another monster, or lose battle)
        
        # Return turn to player
        self.is_player_turn = True
        self.waiting_for_enemy_attack = False
    
    def _draw_attack_effects(self, screen: pg.Surface) -> None:
        """Overlay simple attack animations near the target sprites."""
        if self.attack_duration <= 0 or not self.attack_frames:
            return
        # Player attacking enemy
        if self.player_attack_timer > 0 and hasattr(self, "_enemy_sprite_pos"):
            sx, sy, ssize = self._enemy_sprite_pos
            self._blit_attack(screen, sx - 20, sy - 20, self.player_attack_timer)
        # Enemy attacking player
        if self.enemy_attack_timer > 0 and hasattr(self, "_player_sprite_pos"):
            sx, sy, ssize = self._player_sprite_pos
            self._blit_attack(screen, sx + 40, sy - 10, self.enemy_attack_timer)
    
    def _blit_attack(self, screen: pg.Surface, x: float, y: float, timer: float) -> None:
        """Select frame based on remaining timer and draw it."""
        progress = 1.0 - (timer / self.attack_duration)
        idx = min(len(self.attack_frames) - 1, max(0, int(progress * len(self.attack_frames))))
        frame = self.attack_frames[idx]
        screen.blit(frame, (x, y))

    def _add_float_text(self, text: str, color: tuple[int, int, int], pos: tuple[float, float], ttl: float = 1.0) -> None:
        self.float_texts.append({"text": text, "color": color, "pos": list(pos), "ttl": ttl})
    
    def action_2(self):
        """Action for button 2 - Item"""
        Logger.info("Action 2: Item")
        # Toggle item menu
        self.item_menu_open = not self.item_menu_open
        if self.item_menu_open:
            self.switch_menu_open = False  # Close switch menu if open
    
    def action_3(self):
        """Action for button 3 - Switch"""
        Logger.info("Action 3: Switch")
        # Toggle switch menu (to select different monster from bag)
        self.switch_menu_open = not self.switch_menu_open
        if self.switch_menu_open:
            self.switch_scroll_offset = 0
        if self.switch_menu_open:
            self.item_menu_open = False  # Close item menu if open
    
    def action_4(self):
        """Action for button 4 - Run away"""
        Logger.info("Action 4: Run away")
        self.end_battle()
    @override
    def enter(self) -> None:
        Logger.info("Entering Fight Scene")
        sound_manager.play_bgm("RBY 125 Trainers_ Eyes Meet (Girl).ogg")
        # Re-sync manager with current game scene in case we loaded earlier
        game_scene = scene_manager._scenes.get("game")
        if game_scene and getattr(game_scene, "game_manager", None):
            self.game_manager = game_scene.game_manager
        self.welcome_timer = 0.0
        self.show_welcome = True
        self._normalize_monsters_for_battle()
        
        # Capture pre-battle state so potion effects are temporary
        if self.game_manager and self.game_manager.bag:
            try:
                self._pre_battle_monsters = copy.deepcopy(self.game_manager.bag.monsters)
                Logger.info("Captured pre-battle monster state for temporary potion effects")
            except Exception as e:
                Logger.warning(f"Failed to snapshot pre-battle state: {e}")
                self._pre_battle_monsters = None
        
        # Reset turn system - player goes first
        self.is_player_turn = True
        self.waiting_for_enemy_attack = False
        
        # Reset battle result flags
        self.player_won = False
        self.player_monster_defeated = False
        
        # Get enemy monster from the trainer that triggered the battle
        game_scene = scene_manager._scenes.get("game")
        if game_scene and hasattr(game_scene, "current_battle_trainer") and game_scene.current_battle_trainer:
            trainer = game_scene.current_battle_trainer
            if trainer.monster:
                # Use a deep copy of the trainer's monster for battle
                self.enemy_monster = copy.deepcopy(trainer.monster)
                # Ensure HP is at max at battle start
                self.enemy_monster["hp"] = self.enemy_monster["max_hp"]
                # Store reference to trainer for later (to replace pokemon on win)
                self.current_enemy_trainer = trainer
            else:
                # Fallback if trainer has no monster assigned
                random_element = random.choice(["Fire", "Grass", "Water"])
                self.enemy_monster = {
                    "name": "Enemy Monster",
                    "hp": 150,
                    "max_hp": 150,
                    "level": 30,
                    "attack": 15,
                    "defense": 8,
                    "element": random_element,
                    "bonus_attack": 0,
                    "bonus_defense": 0,
                    "sprite_path": "menu_sprites/menusprite2.png"
                }
                self.current_enemy_trainer = None
        else:
            # Fallback if no trainer reference
            random_element = random.choice(["Fire", "Grass", "Water"])
            self.enemy_monster = {
                "name": "Enemy Monster",
                "hp": 150,
                "max_hp": 150,
                "level": 30,
                "attack": 15,
                "defense": 8,
                "element": random_element,
                "bonus_attack": 0,
                "bonus_defense": 0,
                "sprite_path": "menu_sprites/menusprite2.png"
            }
            self.current_enemy_trainer = None

    @override
    def exit(self) -> None:
        Logger.info("Exiting Fight Scene")
        # Revert temporary potion effects, but keep HP as it ended in battle
        if self._pre_battle_monsters is not None and self.game_manager and self.game_manager.bag:
            try:
                current = self.game_manager.bag.monsters
                # Restore per-monster fields from snapshot when indices match, excluding HP
                for i in range(min(len(current), len(self._pre_battle_monsters))):
                    baseline = self._pre_battle_monsters[i]
                    monster = current[i]
                    # Restore potion-affected stats but preserve battle-earned level ups
                    post_battle_level = monster.get("level", 1)
                    for key in ("level", "attack", "defense", "bonus_attack", "bonus_defense"):
                        if key in baseline:
                            monster[key] = baseline[key]
                    # Restore the post-battle level (from victory rewards)
                    if post_battle_level > baseline.get("level", 1):
                        monster["level"] = post_battle_level
                Logger.info("Cleared temporary potion buffs; preserved battle HP")
            except Exception as e:
                Logger.warning(f"Failed to partially restore pre-battle stats: {e}")
            finally:
                # Clear snapshot to avoid leaking across fights
                self._pre_battle_monsters = None
        sound_manager.play_bgm("The HU - Wolf Totem (Official Music Video) [jM8dCGIm6yc].mp3")

    def end_battle(self):
        # If player won, give rewards: 500 coins and level up winning pokemon
        if self.player_won:
            if self.game_manager and self.game_manager.bag:
                # Award 500 coins
                self.game_manager.bag.add_coins(500)
                Logger.info("Battle won! Earned 500 coins")
                
                # Level up the winning pokemon
                monsters = self.game_manager.bag.monsters
                if monsters and self.current_player_monster_index < len(monsters):
                    winner = monsters[self.current_player_monster_index]
                    winner["level"] = winner.get("level", 1) + 1
                    Logger.info(f"{winner['name']} leveled up to {winner['level']}!")
            
            # Replace enemy trainer's pokemon with a new random one
            if self.current_enemy_trainer:
                from src.scenes.catch_pokemon import CatchPokemonScene
                available_pokemon = CatchPokemonScene.available_pokemon
                
                game_scene = scene_manager._scenes.get("game")
                if game_scene and hasattr(game_scene, "game_manager"):
                    all_trainers = game_scene.game_manager.current_enemy_trainers
                    used_names = {t.monster["name"] for t in all_trainers if t.monster and t != self.current_enemy_trainer}
                else:
                    used_names = set()
                
                self.current_enemy_trainer.assign_random_monster(available_pokemon, used_names)
                Logger.info(f"Enemy trainer's pokemon replaced with {self.current_enemy_trainer.monster['name']}")
        
        scene_manager.change_scene("game")

    @override
    def update(self, dt: float) -> None:
        # Update welcome message timer
        if self.show_welcome:
            self.welcome_timer += dt
            if self.welcome_timer >= self.welcome_duration:
                self.show_welcome = False            
            if input_manager.key_pressed(pg.K_s):
                self.show_welcome = False
            return  # Don't process other inputs during welcome
        
        # Handle menu closing
        if input_manager.key_pressed(pg.K_ESCAPE):
            if self.item_menu_open:
                self.item_menu_open = False
            elif self.switch_menu_open:
                self.switch_menu_open = False
            else:
                self.end_battle()
            return
        
        # Handle switch menu monster selection (click on monster)
        if self.switch_menu_open:
            monsters = self.game_manager.bag.monsters if self.game_manager and self.game_manager.bag else []
            monsters_per_page = 4
            menu_width = 520
            menu_height = 440
            menu_x = (GameSettings.SCREEN_WIDTH - menu_width) // 2
            menu_y = (GameSettings.SCREEN_HEIGHT - menu_height) // 2
            
            # Scroll with up/down keys or page navigation
            if input_manager.key_pressed(pg.K_UP):
                self.switch_scroll_offset = max(0, self.switch_scroll_offset - 1)
            if input_manager.key_pressed(pg.K_DOWN):
                max_offset = max(0, len(monsters) - monsters_per_page)
                self.switch_scroll_offset = min(max_offset, self.switch_scroll_offset + 1)
            
            if input_manager.mouse_pressed(1):  # Left mouse button
                mouse_pos = input_manager.mouse_pos
                
                # Check pagination buttons
                btn_width = 100
                btn_height = 32
                btn_y = menu_y + menu_height - 50
                
                # Previous button
                prev_enabled = self.switch_scroll_offset > 0
                prev_rect = pg.Rect(menu_x + 18, btn_y, btn_width, btn_height)
                if prev_enabled and prev_rect.collidepoint(mouse_pos):
                    self.switch_scroll_offset = max(0, self.switch_scroll_offset - monsters_per_page)
                    return
                
                # Next button
                next_enabled = self.switch_scroll_offset + monsters_per_page < len(monsters)
                next_rect = pg.Rect(menu_x + menu_width - btn_width - 18, btn_y, btn_width, btn_height)
                if next_enabled and next_rect.collidepoint(mouse_pos):
                    self.switch_scroll_offset = min(len(monsters) - monsters_per_page, self.switch_scroll_offset + monsters_per_page)
                    return
                
                # Check if click is on a monster
                start_y = menu_y + 70
                row_h = 78
                visible = monsters[self.switch_scroll_offset:self.switch_scroll_offset + monsters_per_page]
                for i, monster in enumerate(visible):
                    idx = self.switch_scroll_offset + i
                    y_pos = start_y + i * row_h
                    monster_rect = pg.Rect(menu_x + 14, y_pos, menu_width - 28, row_h - 8)
                    if monster_rect.collidepoint(mouse_pos):
                        if idx != self.current_player_monster_index:
                            self.current_player_monster_index = idx
                            Logger.info(f"Switched to {monster['name']}")
                            self.switch_menu_open = False
                            # Clear defeat message if switching to a healthy monster
                            if monster["hp"] > 0:
                                self.player_monster_defeated = False
                        break
            return  # Don't update buttons when menu is open
        
        # Handle item menu interactions (you can add item selection logic here)
        if self.item_menu_open:
            self._handle_item_menu_click()
            return  # Don't update buttons when menu is open
        
        # Advance attack effect timers
        if self.player_attack_timer > 0:
            self.player_attack_timer = max(0.0, self.player_attack_timer - dt)
        if self.enemy_attack_timer > 0:
            self.enemy_attack_timer = max(0.0, self.enemy_attack_timer - dt)
        # Float texts update
        for ft in list(self.float_texts):
            ft["ttl"] -= dt
            ft["pos"][1] -= 20 * dt
        self.float_texts = [ft for ft in self.float_texts if ft["ttl"] > 0]
        
        # Only update buttons if no menus are open and it's player's turn
        if not self.item_menu_open and not self.switch_menu_open and self.is_player_turn:
            self.action_button_1.update(dt)
            self.action_button_2.update(dt)
            self.action_button_3.update(dt)
            self.action_button_4.update(dt)

    @override
    def draw(self, screen: pg.Surface) -> None:
        # 1. Draw background
        if self.background_image:
            screen.blit(self.background_image, (0, 0))
        
        # 2. Draw welcome message if still showing
        if self.show_welcome:
            # Draw semi-transparent overlay
            overlay = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
            overlay.set_alpha(200)
            overlay.fill((0, 0, 0))
            screen.blit(overlay, (0, 0))
            
            # Draw welcome text
            text_rect = self.welcome_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2))
            screen.blit(self.welcome_text, text_rect)
            return  # Don't draw anything else while welcome is showing
        
        # 3. Draw top left banner (for player monster info)
        screen.blit(self.top_left_banner, (0, 0))
        
        # 4. Draw top right banner (for enemy monster info) - flipped
        top_right_x = GameSettings.SCREEN_WIDTH - self.top_banner_width
        screen.blit(self.top_right_banner, (top_right_x, 0))
        
        # 5. Draw bottom banner (for action buttons)
        screen.blit(self.bottom_banner, (0, self.bottom_banner_y))
        
        # 6. Draw action buttons on bottom banner
        self.action_button_1.draw(screen)
        self.action_button_2.draw(screen)
        self.action_button_3.draw(screen)
        self.action_button_4.draw(screen)
        
        # 8. Draw text labels on buttons
        buttons = [
            self.action_button_1,
            self.action_button_2,
            self.action_button_3,
            self.action_button_4
        ]
        
        for i, (button, text) in enumerate(zip(buttons, self.button_texts)):
            # Render black text
            text_surface = self.button_font.render(text, True, (0, 0, 0))  # Black color
            
            # Center text on button
            text_x = button.hitbox.x + (button.hitbox.width - text_surface.get_width()) // 2
            text_y = button.hitbox.y + (button.hitbox.height - text_surface.get_height()) // 2
            
            # Draw black text on button
            screen.blit(text_surface, (text_x, text_y))
        
        # 9. Draw monster information in top banners
        self.draw_player_monster_info(screen)
        self.draw_enemy_monster_info(screen)
        
        # 9.5. Draw monster sprites above bottom banner
        self.draw_player_monster_sprite(screen)
        self.draw_enemy_monster_sprite(screen)
        
        # Attack effects (overlayed near target)
        self._draw_attack_effects(screen)
        # Floating damage/heal texts
        for ft in self.float_texts:
            surf = self.monster_info_font.render(ft["text"], True, ft["color"])
            screen.blit(surf, (ft["pos"][0], ft["pos"][1]))
        
        # 10. Draw battle result messages
        if self.player_won:
            self.draw_win_message(screen)
        elif self.player_monster_defeated:
            self.draw_defeat_message(screen)
        
        # 11. Draw item menu if open
        if self.item_menu_open:
            self.draw_item_menu(screen)
        
        # 12. Draw switch menu if open
        if self.switch_menu_open:
            self.draw_switch_menu(screen)
    
    def load_sprite(self, path: str, size: int) -> pg.Surface:
        """Helper method to load and scale a sprite image"""
        image = pg.image.load(f"assets/images/{path}").convert_alpha()
        return pg.transform.scale(image, (size, size))
    
    def draw_player_monster_sprite(self, screen: pg.Surface) -> None:
        """Draw player monster sprite above bottom banner on the left side"""
        if not self.game_manager or not self.game_manager.bag:
            return
        
        monsters = self.game_manager.bag.monsters
        if not monsters or self.current_player_monster_index >= len(monsters):
            return
        
        monster = monsters[self.current_player_monster_index]
        
        # Position: Above bottom banner, left side
        sprite_size = 150  # Medium size sprite
        sprite_x = 50  # Left side
        sprite_y = self.bottom_banner_y - sprite_size - 20  # Above bottom banner with 20px gap
        
        # Load and draw monster sprite
        monster_sprite = self.load_sprite(monster["sprite_path"], sprite_size)
        screen.blit(monster_sprite, (sprite_x, sprite_y))
        # Cache for attack effect positioning
        self._player_sprite_pos = (sprite_x, sprite_y, sprite_size)
    
    def draw_enemy_monster_sprite(self, screen: pg.Surface) -> None:
        """Draw enemy monster sprite above bottom banner on the right side"""
        if not self.enemy_monster:
            return
        
        # Position: Above bottom banner, right side
        sprite_size = 150  # Medium size sprite
        sprite_x = GameSettings.SCREEN_WIDTH - sprite_size - 50  # Right side
        sprite_y = self.bottom_banner_y - sprite_size - 20  # Above bottom banner with 20px gap
        
        # Load and draw enemy monster sprite
        sprite_path = self.enemy_monster.get("sprite_path", "menu_sprites/menusprite1.png")
        enemy_sprite = self.load_sprite(sprite_path, sprite_size)
        screen.blit(enemy_sprite, (sprite_x, sprite_y))
        # Cache last enemy sprite position for attack effects
        self._enemy_sprite_pos = (sprite_x, sprite_y, sprite_size)
    
    def draw_player_monster_info(self, screen: pg.Surface) -> None:
        """Draw player's current monster info on the left top banner"""
        if not self.game_manager or not self.game_manager.bag:
            return
        
        monsters = self.game_manager.bag.monsters
        if not monsters or self.current_player_monster_index >= len(monsters):
            return
        
        monster = monsters[self.current_player_monster_index]
        
        # Position on left banner (top-left corner)
        banner_x = 30
        banner_y = 40
        
        # 1. Draw monster sprite (small size for banner)
        sprite_size = 80
        monster_sprite = self.load_sprite(monster["sprite_path"], sprite_size)
        screen.blit(monster_sprite, (banner_x, banner_y))
        
        # 2. Draw monster name
        name_text = self.monster_info_font.render(monster["name"], True, (0, 0, 0))
        screen.blit(name_text, (banner_x + sprite_size + 10, banner_y))
        
        # 3. Draw level
        level_text = self.monster_info_font.render(f"Lv.{monster['level']}", True, (0, 0, 0))
        screen.blit(level_text, (banner_x + sprite_size + 10, banner_y + 25))
        
        # 4. Draw HP bar
        hp_ratio = monster["hp"] / monster["max_hp"]
        bar_width = 200
        bar_height = 12
        bar_x = banner_x + sprite_size + 10
        bar_y = banner_y + 50
        
        # HP bar background (black outline)
        pg.draw.rect(screen, (0, 0, 0), (bar_x, bar_y, bar_width, bar_height), 2)
        # HP bar fill (green/red based on HP)
        hp_color = (0, 255, 0) if hp_ratio > 0.5 else (255, 200, 0) if hp_ratio > 0.25 else (255, 0, 0)
        pg.draw.rect(screen, hp_color, (bar_x + 2, bar_y + 2, int((bar_width - 4) * hp_ratio), bar_height - 4))
        
        # 5. Draw HP text
        hp_text = f"HP: {monster['hp']}/{monster['max_hp']}"
        hp_surface = self.monster_info_font.render(hp_text, True, (0, 0, 0))
        screen.blit(hp_surface, (bar_x, bar_y + bar_height + 5))
        
        # 6. Show core stats for clarity
        atk = monster.get("attack", monster.get("damage", 0)) + monster.get("bonus_attack", 0)
        defense = monster.get("defense", 0) + monster.get("bonus_defense", 0)
        element = monster.get("element", "Neutral")
        stats_text = f"ATK:{atk}  DEF:{defense}  Elem:{element}"
        stats_surface = self.monster_info_font.render(stats_text, True, (0, 0, 0))
        screen.blit(stats_surface, (bar_x, bar_y + bar_height + 25))
    
    def draw_enemy_monster_info(self, screen: pg.Surface) -> None:
        """Draw enemy's current monster info on the right top banner"""
        # Position on right banner (top-right corner, aligned right)
        banner_x = GameSettings.SCREEN_WIDTH - self.top_banner_width - 150
        banner_y = 40
        
        # Use enemy_monster data if available, otherwise show placeholder
        if not self.enemy_monster:
            enemy_name = "Enemy Monster"
            enemy_level = 30
            enemy_hp = 120
            enemy_max_hp = 150
        else:
            enemy_name = self.enemy_monster["name"]
            enemy_level = self.enemy_monster.get("level", 1)
            enemy_hp = self.enemy_monster["hp"]
            enemy_max_hp = self.enemy_monster["max_hp"]
        
        # 1. Draw enemy monster sprite (small size for banner)
        if self.enemy_monster:
            sprite_size = 80
            enemy_sprite = self.load_sprite(self.enemy_monster.get("sprite_path", "menu_sprites/menusprite1.png"), sprite_size)
            sprite_x = GameSettings.SCREEN_WIDTH - sprite_size - 50
            screen.blit(enemy_sprite, (sprite_x, banner_y))
        
        # 2. Draw enemy monster name (right-aligned, positioned left of sprite)
        name_text = self.monster_info_font.render(enemy_name, True, (0, 0, 0))
        name_x = GameSettings.SCREEN_WIDTH - name_text.get_width() - 150
        screen.blit(name_text, (name_x, banner_y))
        
        # 3. Draw level (right-aligned, positioned left of sprite)
        level_text = self.monster_info_font.render(f"Lv.{enemy_level}", True, (0, 0, 0))
        level_x = GameSettings.SCREEN_WIDTH - level_text.get_width() - 150
        screen.blit(level_text, (level_x, banner_y + 25))
        
        # 4. Draw HP bar (right-aligned, positioned left of sprite)
        hp_ratio = enemy_hp / enemy_max_hp
        bar_width = 200
        bar_height = 12
        bar_x = GameSettings.SCREEN_WIDTH - bar_width - 150
        bar_y = banner_y + 50
        
        # HP bar background
        pg.draw.rect(screen, (0, 0, 0), (bar_x, bar_y, bar_width, bar_height), 2)
        # HP bar fill
        hp_color = (0, 255, 0) if hp_ratio > 0.5 else (255, 200, 0) if hp_ratio > 0.25 else (255, 0, 0)
        pg.draw.rect(screen, hp_color, (bar_x + 2, bar_y + 2, int((bar_width - 4) * hp_ratio), bar_height - 4))
        
        # 5. Draw HP text (right-aligned, positioned left of sprite)
        hp_text = f"HP: {enemy_hp}/{enemy_max_hp}"
        hp_surface = self.monster_info_font.render(hp_text, True, (0, 0, 0))
        hp_text_x = GameSettings.SCREEN_WIDTH - hp_surface.get_width() - 150
        screen.blit(hp_surface, (hp_text_x, bar_y + bar_height + 5))
        
        # 6. Show enemy element and stats (right-aligned, positioned left of sprite)
        enemy_element = self.enemy_monster.get("element", "Neutral") if self.enemy_monster else "Neutral"
        enemy_attack = self.enemy_monster.get("attack", self.enemy_monster.get("damage", 0)) if self.enemy_monster else 0
        enemy_defense = self.enemy_monster.get("defense", 0) if self.enemy_monster else 0
        stats_text = f"Elem:{enemy_element}  ATK:{enemy_attack}  DEF:{enemy_defense}"
        stats_surface = self.monster_info_font.render(stats_text, True, (0, 0, 0))
        stats_x = GameSettings.SCREEN_WIDTH - stats_surface.get_width() - 150
        screen.blit(stats_surface, (stats_x, bar_y + bar_height + 25))
    
    def draw_item_menu(self, screen: pg.Surface) -> None:
        """Draw item selection menu overlay"""
        if not self.game_manager or not self.game_manager.bag:
            return
        
        items = self.game_manager.bag.items
        
        # Draw semi-transparent overlay
        overlay = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        overlay.set_alpha(200)
        overlay.fill((10, 10, 20))
        screen.blit(overlay, (0, 0))
        
        # Draw menu panel
        menu_width = 480
        menu_height = 360
        menu_x = (GameSettings.SCREEN_WIDTH - menu_width) // 2
        menu_y = (GameSettings.SCREEN_HEIGHT - menu_height) // 2
        
        menu_rect = pg.Rect(menu_x, menu_y, menu_width, menu_height)
        pg.draw.rect(screen, (28, 28, 38), menu_rect, border_radius=8)
        pg.draw.rect(screen, (120, 200, 255), menu_rect, 3, border_radius=8)
        
        # Draw title
        title_text = self.monster_info_font.render("Items", True, (255, 255, 255))
        title_x = menu_x + (menu_width - title_text.get_width()) // 2
        screen.blit(title_text, (title_x, menu_y + 12))
        
        # Draw items list with icons
        start_y = menu_y + 60
        row_h = 54
        icon_size = 40
        for i, item in enumerate(items):
            row_y = start_y + i * row_h
            item_rect = pg.Rect(menu_x + 14, row_y, menu_width - 28, row_h - 6)
            pg.draw.rect(screen, (42, 42, 56), item_rect, border_radius=6)
            pg.draw.rect(screen, (90, 150, 210), item_rect, 1, border_radius=6)
            
            # Icon
            sprite = self.load_sprite(item.get("sprite_path", "ingame_ui/potion.png"), icon_size)
            screen.blit(sprite, (item_rect.x + 8, item_rect.y + (row_h - icon_size) // 2))
            
            # Name and count
            name_text = self.item_menu_font.render(item["name"], True, (240, 240, 240))
            count_text = self.item_menu_font.render(f"x{item['count']}", True, (180, 240, 255))
            screen.blit(name_text, (item_rect.x + 8 + icon_size + 10, item_rect.y + 6))
            screen.blit(count_text, (item_rect.right - count_text.get_width() - 12, item_rect.y + 6))
            
            # Effect hint per item
            effect_lookup = {
                "Heal Potion": "+40 HP",
                "Potion": "+40 HP",
                "Strength Potion": "+5 ATK",
                "Defense Potion": "+4 DEF",
                "Pokeball": "Catch chance",
            }
            effect = effect_lookup.get(item["name"], "Use in battle")
            effect_surface = self.item_menu_font.render(effect, True, (170, 210, 240))
            screen.blit(effect_surface, (item_rect.x + 8 + icon_size + 10, item_rect.y + 26))
        
        # Show general hint
        hint_lines = [
            "Click an item to use it on your active monster.",
            "Press ESC to close",
        ]
        for i, text in enumerate(hint_lines):
            hint_surface = self.item_menu_font.render(text, True, (150, 220, 255))
            screen.blit(hint_surface, (menu_x + 20, menu_y + menu_height - 60 + i * 22))
    
    def _handle_item_menu_click(self) -> None:
        """Handle mouse clicks while the item menu is open."""
        if not (self.game_manager and self.game_manager.bag):
            return
        items = self.game_manager.bag.items
        menu_width = 480
        menu_height = 360
        menu_x = (GameSettings.SCREEN_WIDTH - menu_width) // 2
        menu_y = (GameSettings.SCREEN_HEIGHT - menu_height) // 2
        start_y = menu_y + 60
        row_h = 54
        if input_manager.mouse_pressed(1):
            mouse_pos = input_manager.mouse_pos
            for i, item in enumerate(items):
                item_rect = pg.Rect(menu_x + 14, start_y + i * row_h, menu_width - 28, row_h - 6)
                if item_rect.collidepoint(mouse_pos):
                    self._use_battle_item(item.get("name", ""))
                    break
    
    def draw_switch_menu(self, screen: pg.Surface) -> None:
        """Draw monster switch selection menu overlay"""
        if not self.game_manager or not self.game_manager.bag:
            return
        
        monsters = self.game_manager.bag.monsters
        overlay = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        overlay.set_alpha(200)
        overlay.fill((10, 10, 20))
        screen.blit(overlay, (0, 0))
        
        menu_width = 520
        menu_height = 440
        menu_x = (GameSettings.SCREEN_WIDTH - menu_width) // 2
        menu_y = (GameSettings.SCREEN_HEIGHT - menu_height) // 2
        menu_rect = pg.Rect(menu_x, menu_y, menu_width, menu_height)
        pg.draw.rect(screen, (28, 28, 38), menu_rect, border_radius=8)
        pg.draw.rect(screen, (120, 200, 255), menu_rect, 3, border_radius=8)
        
        title_text = self.monster_info_font.render("Switch Monster", True, (255, 255, 255))
        title_x = menu_x + (menu_width - title_text.get_width()) // 2
        screen.blit(title_text, (title_x, menu_y + 12))
        
        start_y = menu_y + 50
        sprite_size = 56
        row_h = 78
        visible_monsters = monsters[self.switch_scroll_offset:self.switch_scroll_offset + 4]
        
        for i, monster in enumerate(visible_monsters):
            idx = self.switch_scroll_offset + i
            y_pos = start_y + i * row_h
            card_rect = pg.Rect(menu_x + 14, y_pos, menu_width - 28, row_h - 8)
            pg.draw.rect(screen, (42, 42, 56), card_rect, border_radius=8)
            pg.draw.rect(screen, (90, 150, 210), card_rect, 1, border_radius=8)
            if idx == self.current_player_monster_index:
                pg.draw.rect(screen, (160, 220, 255), card_rect, 3, border_radius=8)
            
            monster_sprite = self.load_sprite(monster["sprite_path"], sprite_size)
            screen.blit(monster_sprite, (card_rect.x + 10, card_rect.y + (row_h - sprite_size) // 2 - 4))
            
            name_text = f"{monster['name']} Lv.{monster['level']}"
            name_surface = self.monster_info_font.render(name_text, True, (240, 240, 240))
            hp_text = f"HP: {monster['hp']}/{monster['max_hp']}"
            hp_surface = self.monster_info_font.render(hp_text, True, (200, 200, 200))
            screen.blit(name_surface, (card_rect.x + 10 + sprite_size + 14, card_rect.y + 6))
            screen.blit(hp_surface, (card_rect.x + 10 + sprite_size + 14, card_rect.y + 34))
        
        # Pagination info and buttons
        monsters_per_page = 4
        total_pages = (len(monsters) + monsters_per_page - 1) // monsters_per_page if monsters else 1
        current_page = (self.switch_scroll_offset // monsters_per_page) + 1
        
        # Page indicator
        page_text = f"Page {current_page}/{total_pages}"
        page_surface = self.monster_info_font.render(page_text, True, (200, 220, 255))
        screen.blit(page_surface, (menu_x + 18, menu_y + menu_height - 75))
        
        # Previous/Next buttons
        if total_pages > 1:
            btn_width = 100
            btn_height = 32
            btn_y = menu_y + menu_height - 50
            
            # Previous button
            prev_enabled = self.switch_scroll_offset > 0
            prev_color = (80, 150, 200) if prev_enabled else (50, 50, 60)
            prev_rect = pg.Rect(menu_x + 18, btn_y, btn_width, btn_height)
            pg.draw.rect(screen, prev_color, prev_rect, border_radius=6)
            prev_text = self.monster_info_font.render("◀ Prev", True, (255, 255, 255) if prev_enabled else (120, 120, 120))
            prev_text_x = prev_rect.x + (btn_width - prev_text.get_width()) // 2
            prev_text_y = prev_rect.y + (btn_height - prev_text.get_height()) // 2
            screen.blit(prev_text, (prev_text_x, prev_text_y))
            
            # Next button
            next_enabled = self.switch_scroll_offset + monsters_per_page < len(monsters)
            next_color = (80, 150, 200) if next_enabled else (50, 50, 60)
            next_rect = pg.Rect(menu_x + menu_width - btn_width - 18, btn_y, btn_width, btn_height)
            pg.draw.rect(screen, next_color, next_rect, border_radius=6)
            next_text = self.monster_info_font.render("Next ▶", True, (255, 255, 255) if next_enabled else (120, 120, 120))
            next_text_x = next_rect.x + (btn_width - next_text.get_width()) // 2
            next_text_y = next_rect.y + (btn_height - next_text.get_height()) // 2
            screen.blit(next_text, (next_text_x, next_text_y))
        
        hint = self.monster_info_font.render("Click monster to switch • ESC to close", True, (200, 220, 255))
        screen.blit(hint, (menu_x + 18, menu_y + menu_height - 24))
    
    def draw_win_message(self, screen: pg.Surface) -> None:
        """Draw 'You Win!' message"""
        # Draw semi-transparent overlay
        overlay = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        overlay.set_alpha(180)
        overlay.fill((0, 0, 0))
        screen.blit(overlay, (0, 0))
        
        # Render win text
        win_text = self.title_font.render("YOU WIN!", True, (0, 255, 0))  # Green color
        
        # Center text on screen
        text_rect = win_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2))
        screen.blit(win_text, text_rect)
        
        # Optional: Add instruction text
        instruction_text = self.monster_info_font.render("Press ESC to return to game", True, (255, 255, 255))
        instruction_rect = instruction_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 + 60))
        screen.blit(instruction_text, instruction_rect)
    
    def draw_defeat_message(self, screen: pg.Surface) -> None:
        """Draw 'Your monster lost, switch monster' message"""
        # Draw semi-transparent overlay
        overlay = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        overlay.set_alpha(150)
        overlay.fill((0, 0, 0))
        screen.blit(overlay, (0, 0))
        
        # Get current monster name
        monster_name = "Your monster"
        if self.game_manager and self.game_manager.bag:
            monsters = self.game_manager.bag.monsters
            if monsters and self.current_player_monster_index < len(monsters):
                monster_name = monsters[self.current_player_monster_index]["name"]
        
        # Render defeat text
        defeat_text = self.title_font.render(f"{monster_name} is defeated!", True, (255, 0, 0))  # Red color
        
        # Center text on screen
        text_rect = defeat_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 - 30))
        screen.blit(defeat_text, text_rect)
        
        # Render instruction text
        instruction_text = self.monster_info_font.render("Switch to another monster or use items!", True, (255, 255, 255))
        instruction_rect = instruction_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT // 2 + 20))
        screen.blit(instruction_text, instruction_rect)