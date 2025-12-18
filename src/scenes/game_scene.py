import pygame as pg
import threading
import time
import math

from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position, Direction
from src.core.services import sound_manager
from src.sprites import Sprite
from typing import override
from src.interface.components import Button, Checkbox
from src.core.services import scene_manager, sound_manager, input_manager, resource_manager
from src.interface.components.slider import Slider
from src.data.shop_inventory import DEFAULT_SHOP_ITEMS, ShopItem
from src.utils.definition import Item
from src.sprites import Animation
from typing import override, Dict, Tuple
# from src.interface.components.chat_overlay import ChatOverlay

class GameScene(Scene):
    game_manager: GameManager
    online_manager: OnlineManager | None
    sprite_online: Sprite
    #button 
    setting_button: Button
    backpack_button : Button
    
    mute_checkbox: Checkbox
    volume_slider: Slider

    save_button : Button
    load_button : Button
    
    # Shop overlay
    shop_overlay_visible: bool
    shop_overlay_x: int
    shop_overlay_y: int
    shop_overlay_width: int
    shop_overlay_height: int
    shop_overlay_close_button: Button
    shop_buy_button: Button
    shop_sell_button: Button
    shop_mode: str  # "buy" or "sell"
    shop_scroll_offset: int
    shop_items: list[ShopItem]

    def load_sprite(self, path: str, size: int) -> pg.Surface:
        """Loads, converts, and scales a sprite."""
        image = pg.image.load(f"assets/images/{path}").convert_alpha()
        return pg.transform.scale(image, (size, size))
    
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
        # 1. duu ni haalttai esehiig ni shalgaad text uguh heseg
        if is_muted:
            text_content = "Muted"
            color = (200, 50, 50) # haalttai baigaag zaaj baigaa
        else:
            text_content = "Unmuted" 
            color = (255, 255, 255) # duu neelttei baigaag zaaj baigaa
        
        self.mute_text_surf = self.ui_font.render(text_content, True, color)
    
        # 3. bainga bairshil shalgana uchir ni bainga hudluh bolomjtoi
        self.mute_text_rect = self.mute_text_surf.get_rect()
        self.mute_text_rect.left = self.mute_checkbox.hitbox.right + 20
        self.mute_text_rect.centery = self.mute_checkbox.hitbox.centery

    def save_game(self)-> None:
        self.game_manager.save("saves/game0.json") 
        
    def load_game(self) -> None:
        new_manager = GameManager.load("saves/game0.json") 
        if new_manager:
            # Replace the current game manager with the newly loaded one
            self.game_manager = new_manager
            Logger.info("Game state loaded successfully.")
            # Important: Close the settings overlay after loading to return to the game
            self.close_setting_overlay() 
    def __init__(self):
        super().__init__()
        # Game Manager
        manager = GameManager.load("saves/game0.json")
        if manager is None:
            Logger.error("Failed to load game manager")
            exit(1)
        self.game_manager = manager
        
        # Online Manager
        if GameSettings.IS_ONLINE:
            self.online_manager = OnlineManager()
            # self.chat_overlay = ChatOverlay(
            #     send_callback=..., <- send chat method
            #     get_messages=..., <- get chat messages method
            # )
        else:
            self.online_manager = None
        self.remote_sprites: dict[int, Animation] = {}
        self._chat_bubbles: Dict[int, Tuple[str, str]] = {}
        self._last_chat_id_seen = 0
        
        # Track the current enemy trainer in battle
        self.current_battle_trainer = None
        
        self.backpack_overlay_visible = False 

        backpack_overlay_width = 700
        backpack_overlay_height = 400
        self.backpack_overlay_x = (GameSettings.SCREEN_WIDTH- backpack_overlay_width)//2
        self.backpack_overlay_y = (GameSettings.SCREEN_HEIGHT- backpack_overlay_height)//2

        self.backpack_overlay_rect = pg.Rect(
            self.backpack_overlay_x, self.backpack_overlay_y, 
            backpack_overlay_width, backpack_overlay_height
        )
        backpack_back_button_x = self.backpack_overlay_x + backpack_overlay_width - 90
        backpack_back_button_y = self.backpack_overlay_y + backpack_overlay_height - 390

        self.backpack_overlay_close_button = Button(
        "UI/button_x.png", "UI/button_x_hover.png",
        backpack_back_button_x, backpack_back_button_y, 75, 75,
        lambda: self.close_backpack_overlay())
        
        # Track selection and clickable regions inside the backpack overlay
        self.selected_monster_index: int = 0
        self._backpack_layout: dict | None = None

        self.setting_overlay_visible: bool = False
        
        overlay_width = 700
        overlay_height = 400
        overlay_x = (GameSettings.SCREEN_WIDTH- overlay_width)//2
        overlay_y = (GameSettings.SCREEN_HEIGHT- overlay_height)//2
        
        checkbox_x = overlay_x + 50
        checkbox_y = overlay_y + 50

        back_button_x = overlay_x + overlay_width - 70
        back_button_y = overlay_y + overlay_height - 390

        slider_x = overlay_x + 50 
        slider_y = checkbox_y + 80  #  checkboxiin door bairluulah
        slider_width = 600
        slider_height = 10
        
        # Set default initial volume to 50%
        initial_vol = 0.5
        sound_manager.set_volume(initial_vol)
        

        self.volume_slider = Slider(
            slider_x, slider_y, slider_width, slider_height,
            min_val= 0.0, max_val= 1.0 ,
            initial_val = initial_vol ,
            callback = lambda vol: self.on_volume_change(vol),
            knob_image_path = "assets/images/UI/raw/UI_Flat_Button02a_1.png" 
        )


        button_y = slider_y + 80 
        button_width = 110  
        button_height = 50  

        self.save_button = Button(
            "UI/button_save.png", "UI/button_save_hover.png", 
            overlay_x + 50, button_y, button_width, button_height, 
            lambda: self.save_game()
        )
        self.load_button = Button(
            "UI/button_load.png", "UI/button_load_hover.png", 
            overlay_x + 50 + button_width + 30, button_y, button_width, button_height, 
            lambda: self.load_game()
        )
        self.overlay_back_button = Button(
            "UI/button_x.png", "UI/button_x_hover.png",
            back_button_x, back_button_y, 55, 55,
            lambda: self.close_setting_overlay()
        )
        
        self.mute_checkbox = Checkbox(
            "UI/raw/UI_Flat_ToggleOff01a.png","UI/raw/UI_Flat_ToggleOn01a.png",   
            checkbox_x, checkbox_y, 40, 40,                             
            lambda checked: self.toggle_audio_mute(checked) 
        )
        #duu haalttai neeltteg geh text
        self.ui_font = pg.font.Font(None, 40)
        self.bush_font = resource_manager.get_font("Minecraft.ttf", 36)
        
        # 2. haalttai gej uzne
        self.update_mute_text(False)

        
        self.update_volume_text(initial_vol)

        px, py = GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT * 3 // 4 
        self.backpack_button = Button(
            "UI/button_backpack.png", "UI/button_backpack_hover.png",
            px + 450, py - 525, 75, 75,
            lambda: self.toggle_backpack_overlay()
        )
        
        self.setting_button = Button(
            "UI/button_setting.png", "UI/button_setting_hover.png",
            px + 525, py- 525, 75, 75,
            lambda: self.show_setting_overlay()
        )
        # Navigation button placed next to backpack button
        self.navigation_button = Button(
            "UI/location.jpg", "UI/location_hover.jpg",
            px + 375, py - 525, 75, 75,
            lambda: self.toggle_navigation_panel()
        )
        # toglogch PokemonBush tile deer baigaa esehiig shalgah
        self.on_pokemon_bush: bool = False
        
        # Shop overlay initialization
        self.shop_overlay_visible = False
        self.shop_overlay_width = 800
        self.shop_overlay_height = 500
        self.shop_overlay_x = (GameSettings.SCREEN_WIDTH - self.shop_overlay_width) // 2
        self.shop_overlay_y = (GameSettings.SCREEN_HEIGHT - self.shop_overlay_height) // 2
        self.shop_mode = "buy"
        self.shop_scroll_offset = 0
        self.shop_items = DEFAULT_SHOP_ITEMS.copy()
        
        # Shop overlay buttons
        self.shop_overlay_close_button = Button(
            "UI/button_x.png", "UI/button_x_hover.png",
            self.shop_overlay_x + self.shop_overlay_width - 90,
            self.shop_overlay_y + 10,
            75, 75,
            lambda: self.close_shop_overlay()
        )
        
        self.shop_buy_button = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            self.shop_overlay_x + 50,
            self.shop_overlay_y + 50,
            120, 40,
            lambda: self.set_shop_mode("buy")
        )
        
        self.shop_sell_button = Button(
            "UI/raw/UI_Flat_Bar01a.png", "UI/raw/UI_Flat_Bar01a.png",
            self.shop_overlay_x + 180,
            self.shop_overlay_y + 50,
            120, 40,
            lambda: self.set_shop_mode("sell")
        )  

        # Minimap state (click to expand)
        self.minimap_expanded: bool = False
        self.minimap_cache: dict[str, tuple[pg.Surface, pg.Surface]] = {}
        self._minimap_small_rect: pg.Rect | None = None
        self._minimap_large_rect: pg.Rect | None = None
        self._minimap_small_max = 300  # pixels (small minimap width/height cap)
        self._minimap_large_max = 800  # pixels (expanded minimap width/height cap)

        # Navigation UI / state
        self.navigation_panel_visible: bool = False
        self.navigation_places: list[dict] = []
        self.navigation_item_rects: list[pg.Rect] = []
        self.navigation_path_tiles: list[tuple[int, int]] = []
        self.navigation_path_pixels: list[pg.Vector2] = []
        self.navigation_active: bool = False  # indicates path exists to show on minimap
        self.navigation_panel_rect: pg.Rect | None = None

        # Navigation path-follow speed modifier (1.0 = player speed)
        self.navigation_speed_scale = 1.0
        
        # Make sure legacy saves gain new stats/items for elements, potions, and evolution
        self._normalize_monsters_for_new_stats()
        self._ensure_core_items()
        
    def toggle_audio_mute(self, checked: bool) -> None:
            
            if checked:
                sound_manager.mute()  
            else:
                sound_manager.unmute()  
            self.update_mute_text(checked)
    
    def _normalize_monsters_for_new_stats(self) -> None:
        """Backfill element, attack, defense, and stage on monsters loaded from older saves."""
        if not self.game_manager or not self.game_manager.bag:
            return
        element_lookup = {
            "Pikachu": "Water",      # Mapped to Water (was Electric)
            "Raichu": "Water",       # Mapped to Water (was Electric)
            "Charizard": "Fire",
            "Mega Charizard": "Fire",
            "Blastoise": "Water",
            "Mega Blastoise": "Water",
            "Venusaur": "Grass",
            "Mega Venusaur": "Grass",
            "Gengar": "Neutral",     # No element advantage (was Ghost)
            "Mega Gengar": "Neutral", # No element advantage (was Ghost)
            "Dragonite": "Neutral",   # No element advantage (was Dragon)
            "Dragonite Prime": "Neutral", # No element advantage (was Dragon)
            "Snorlax": "Neutral",     # No element advantage (was Normal)
            "Lucario": "Neutral",     # No element advantage (was Fighting)
            "Garchomp": "Neutral",    # No element advantage (was Dragon)
            "Mewtwo": "Neutral",      # No element advantage (was Psychic)
        }
        for monster in self.game_manager.bag.monsters:
            # Default to neutral element and zero defense if not present
            monster.setdefault("element", element_lookup.get(monster.get("name", ""), "Neutral"))
            monster.setdefault("attack", monster.get("damage", 10))
            monster.setdefault("defense", 0)
            monster.setdefault("stage", 1)
            # Clean up legacy potion-less saves so buffs work
            monster.setdefault("bonus_attack", 0)
            monster.setdefault("bonus_defense", 0)
    
    def _ensure_core_items(self) -> None:
        """Guarantee the three required potions exist and migrate old Potion -> Heal Potion."""
        if not self.game_manager or not self.game_manager.bag:
            return
        bag_items = self.game_manager.bag.items
        # Rename legacy "Potion" to "Heal Potion"
        for item in bag_items:
            if item.get("name") == "Potion":
                item["name"] = "Heal Potion"
        def _ensure_item(name: str, sprite: str, count: int = 2):
            for item in bag_items:
                if item.get("name") == name:
                    return
            bag_items.append({"name": name, "count": count, "sprite_path": sprite})
        _ensure_item("Heal Potion", "ingame_ui/potion.png")
        _ensure_item("Strength Potion", "ingame_ui/baricon5.png")
        _ensure_item("Defense Potion", "ingame_ui/baricon6.png")
    
    def _rebuild_backpack_layout(self) -> dict:
        """Compute slot rectangles for monsters and items to keep drawing/interaction in sync."""
        ITEM_SLOT_SIZE = 64
        ITEM_PADDING = 20
        MONSTER_COLUMNS = 2
        ITEM_COLUMNS = 5
        start_x = self.backpack_overlay_x + ITEM_PADDING
        start_y = self.backpack_overlay_y + ITEM_PADDING + 70
        layout = {
            "monster_slots": [],
            "item_slots": [],
            "evolve_buttons": [],
            "ITEM_SLOT_SIZE": ITEM_SLOT_SIZE,
            "ITEM_PADDING": ITEM_PADDING,
            "start_x": start_x,
            "start_y": start_y,
        }
        monsters_list = self.game_manager.bag.monsters
        if monsters_list:
            self.selected_monster_index = min(self.selected_monster_index, len(monsters_list) - 1)
        # Only show up to 6 monsters (team cap)
        for i, _ in enumerate(monsters_list[:6]):
            column_width = ITEM_SLOT_SIZE + ITEM_PADDING + 220 + ITEM_PADDING
            slot_x = start_x + (i % MONSTER_COLUMNS) * column_width
            slot_y = start_y + (i // MONSTER_COLUMNS) * (ITEM_SLOT_SIZE + ITEM_PADDING * 3 + 30)
            slot_rect = pg.Rect(slot_x, slot_y, ITEM_SLOT_SIZE, ITEM_SLOT_SIZE)
            layout["monster_slots"].append({"rect": slot_rect, "index": i})
            evolve_rect = pg.Rect(slot_x + ITEM_SLOT_SIZE + 120, slot_y + 34, 90, 26)
            layout["evolve_buttons"].append({"rect": evolve_rect, "index": i})
        # Fixed items position: always place items after max possible monster rows (3 rows for 6 monsters)
        max_monster_rows = 3  # Maximum rows for 6 monsters in 2 columns
        items_start_y = start_y + max_monster_rows * (ITEM_SLOT_SIZE + ITEM_PADDING * 3 + 30) -50
        for j, _ in enumerate(self.game_manager.bag.items):
            slot_x = start_x + (j % ITEM_COLUMNS) * (ITEM_SLOT_SIZE + ITEM_PADDING)
            slot_y = items_start_y + (j // ITEM_COLUMNS) * (ITEM_SLOT_SIZE + ITEM_PADDING)
            slot_rect = pg.Rect(slot_x, slot_y, ITEM_SLOT_SIZE, ITEM_SLOT_SIZE)
            layout["item_slots"].append({"rect": slot_rect, "index": j})
        layout["items_start_y"] = items_start_y
        self._backpack_layout = layout
        return layout
    
    def _can_evolve(self, monster_index: int) -> bool:
        monsters = self.game_manager.bag.monsters
        if not (0 <= monster_index < len(monsters)):
            return False
        monster = monsters[monster_index]
        evo = monster.get("evolution")
        if not evo or monster.get("stage", 1) >= 2:
            return False
        required_level = evo.get("level_requirement", monster.get("level", 1) + 1)
        return monster.get("level", 1) >= required_level
    
    def _evolve_monster(self, monster_index: int) -> None:
        """Apply evolution stats and sprite change when requirements are met."""
        monsters = self.game_manager.bag.monsters
        if not (0 <= monster_index < len(monsters)):
            return
        monster = monsters[monster_index]
        evo = monster.get("evolution")
        if not evo:
            Logger.warning("No evolution data for this monster.")
            return
        if not self._can_evolve(monster_index):
            Logger.info("Level is too low to evolve this monster.")
            return
        monster["stage"] = monster.get("stage", 1) + 1
        monster["name"] = evo.get("name", monster["name"])
        monster["sprite_path"] = evo.get("sprite_path", monster["sprite_path"])
        monster["max_hp"] = monster.get("max_hp", monster.get("hp", 100)) + evo.get("hp_increase", 10)
        monster["hp"] = monster["max_hp"]
        monster["attack"] = monster.get("attack", monster.get("damage", 10)) + evo.get("attack_increase", 5)
        monster["defense"] = monster.get("defense", 0) + evo.get("defense_increase", 3)
        monster.setdefault("bonus_attack", 0)
        monster.setdefault("bonus_defense", 0)
        Logger.info(f"{monster['name']} evolved successfully!")
        # Persist immediately so progress is not lost
        self.game_manager.save("saves/game0.json")
    
    def _apply_item_effect(self, monster: dict, item_name: str) -> tuple[bool, int, int, int]:
        """
        Mutate the monster stats based on the item.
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
            monster["level"] = monster.get("level", 1) + 1
            return True, 0, 5, 0
        if item_name == "Defense Potion":
            monster["bonus_defense"] = monster.get("bonus_defense", 0) + 4
            monster["defense"] = monster.get("defense", 0)
            return True, 0, 0, 4
        return False, 0, 0, 0
    
    def _use_backpack_item(self, item_index: int) -> None:
        """Use an item from the backpack overlay on the selected monster."""
        items = self.game_manager.bag.items
        if not (0 <= item_index < len(items)):
            return
        monsters = self.game_manager.bag.monsters
        if not monsters:
            return
        monster = monsters[min(self.selected_monster_index, len(monsters) - 1)]
        item = items[item_index]
        if item.get("count", 0) <= 0:
            Logger.warning("No more of this item left.")
            return
        applied, _, _, _ = self._apply_item_effect(monster, item.get("name", ""))
        if not applied:
            return
        if self.game_manager.bag.remove_item(item["name"], 1):
            Logger.info(f"Used {item['name']} on {monster['name']}.")

    def toggle_backpack_overlay(self):     
        self.backpack_overlay_visible = not self.backpack_overlay_visible   
        if self.backpack_overlay_visible:
            self.setting_overlay_visible = False
            
    @override
    def enter(self) -> None:
        sound_manager.play_bgm("We Wish You a Merry Christmas with Lyrics _ Christmas Carol & Song.mp3")
        if self.online_manager:
            self.online_manager.enter()
        
    @override
    def exit(self) -> None:
        if self.online_manager:
            self.online_manager.exit()
    def show_setting_overlay(self) -> None:
        self.setting_overlay_visible = True
        self.backpack_overlay_visible = False
    def close_setting_overlay(self) -> None:
        self.setting_overlay_visible = False
    def close_backpack_overlay(self) -> None:
        self.backpack_overlay_visible = False
    
    def show_shop_overlay(self) -> None:
        self.shop_overlay_visible = True
        self.backpack_overlay_visible = False
        self.setting_overlay_visible = False
        self.shop_scroll_offset = 0
    
    def close_shop_overlay(self) -> None:
        self.shop_overlay_visible = False
        self.shop_scroll_offset = 0
    
    def set_shop_mode(self, mode: str) -> None:
        self.shop_mode = mode
        self.shop_scroll_offset = 0    
    
    @override
    def update(self, dt: float):
        

        # daraagiin map baigaag shalgah
        self.game_manager.try_switch_map()            
        
        # Update player and other data
        if self.game_manager.player:
            player_rect = pg.Rect(
                self.game_manager.player.position.x,
                self.game_manager.player.position.y,
                GameSettings.TILE_SIZE,
                GameSettings.TILE_SIZE
            )
            bush_rects= self.game_manager.current_map.check_bush_map()
            self.on_pokemon_bush = False
            for bush_rect in bush_rects:
                if bush_rect.colliderect(player_rect):
                    self.on_pokemon_bush = True
                    break
            if self.on_pokemon_bush and input_manager.key_pressed(pg.K_b):
                Logger.info("player in bush tile")
                scene_manager.change_scene("catch")
                return            
            self.game_manager.player.update(dt)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)
        for seller in self.game_manager.current_sellers:
            seller.update(dt)
            # Check if seller is detected and player presses M
            if seller.detected and input_manager.key_pressed(pg.K_m):
                self.show_shop_overlay()
        
        self.game_manager.bag.update(dt)
        #if input_manager.key_pressed(pg.K_b):
         #   scene_manager.change_scene("backpack")
          #  return
        self.backpack_button.update(dt)
        self.setting_button.update(dt)
        self.navigation_button.update(dt)
        if self.backpack_overlay_visible:
            # Build rectangles so clicks line up with what we draw
            layout = self._rebuild_backpack_layout()
            if input_manager.mouse_pressed(1):
                mouse_pos = input_manager.mouse_pos
                # Select monster
                for entry in layout["monster_slots"]:
                    if entry["rect"].collidepoint(mouse_pos):
                        self.selected_monster_index = entry["index"]
                        break
                # Trigger evolution if eligible
                for entry in layout["evolve_buttons"]:
                    if entry["rect"].collidepoint(mouse_pos) and self._can_evolve(entry["index"]):
                        self._evolve_monster(entry["index"])
                        break
                # Use items directly from backpack
                for entry in layout["item_slots"]:
                    if entry["rect"].collidepoint(mouse_pos):
                        self._use_backpack_item(entry["index"])
                        break
        if self.navigation_panel_visible:
            self._update_navigation_panel_input()
        # If map switched during navigation, clear path
        if self.navigation_active and self.game_manager.should_change_scene:
            self.navigation_path_tiles.clear()
            self.navigation_path_pixels.clear()
            self.navigation_active = False
            if self.game_manager.player:
                self.game_manager.player.auto_moving = False
        # Trim navigation path based on player progress
        if self.navigation_active:
            self._update_navigation_progress()
        if self.setting_overlay_visible:
            self.overlay_back_button.update(dt)
            self.mute_checkbox.update(dt)
            self.volume_slider.update(dt)
            self.save_button.update(dt)
            self.load_button.update(dt)

        if self.backpack_overlay_visible:
            self.backpack_overlay_close_button.update(dt)
        
        if self.shop_overlay_visible:
            self.shop_overlay_close_button.update(dt)
            self.shop_buy_button.update(dt)
            self.shop_sell_button.update(dt)
            # Handle scrolling
            if input_manager.key_pressed(pg.K_UP) or input_manager.key_pressed(pg.K_w):
                self.shop_scroll_offset = max(0, self.shop_scroll_offset - 1)
            if input_manager.key_pressed(pg.K_DOWN) or input_manager.key_pressed(pg.K_s):
                self.shop_scroll_offset += 1
            # Handle item clicks
            self._handle_shop_item_clicks()
        
        if self.game_manager.player is not None and self.online_manager is not None:
            direction_name = self.game_manager.player.direction.name if self.game_manager.player.direction else "DOWN"
            moving = any([
                input_manager.key_down(pg.K_LEFT), input_manager.key_down(pg.K_a),
                input_manager.key_down(pg.K_RIGHT), input_manager.key_down(pg.K_d),
                input_manager.key_down(pg.K_UP), input_manager.key_down(pg.K_w),
                input_manager.key_down(pg.K_DOWN), input_manager.key_down(pg.K_s),
                self.game_manager.player.auto_moving,
            ])
            _ = self.online_manager.update(
                self.game_manager.player.position.x, 
                self.game_manager.player.position.y,
                self.game_manager.current_map.path_name,
                direction=direction_name,
                moving=moving
            )

        # Minimap toggle logic (click to expand/collapse)
        self._update_minimap_state()

        
    @override
    def draw(self, screen: pg.Surface):    
        if self.game_manager.player:
            '''
            [TODO HACKATHON 3]
            Implement the camera algorithm logic here
            Right now it's hard coded, you need to follow the player's positions
            you may use the below example, but the function still incorrect, you may trace the entity.py
            '''
            camera = self.game_manager.player.camera
            # camera = PositionCamera(16 * GameSettings.TILE_SIZE, 30 * GameSettings.TILE_SIZE)
            self.game_manager.current_map.draw(screen, camera)
            self.game_manager.player.draw(screen, camera)
        else:
            camera = PositionCamera(0, 0)
            self.game_manager.current_map.draw(screen, camera)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.draw(screen, camera)
        for seller in self.game_manager.current_sellers:
            seller.draw(screen, camera)
        
        # Draw navigation path on main game view
        if self.navigation_active and self.navigation_path_pixels and self.game_manager.player:
            self._draw_world_path(screen, camera)
        
        self.game_manager.bag.draw(screen)
        if self.online_manager and self.game_manager.player:
            list_online = self.online_manager.get_list_players()
            existing_ids = set(self.remote_sprites.keys())
            current_ids = set()
            for player in list_online:
                if player["map"] != self.game_manager.current_map.path_name:
                    continue
                pid = player["id"]
                current_ids.add(pid)
                anim = self.remote_sprites.get(pid)
                if anim is None:
                    anim = Animation(
                        "character/ow3.png", ["down", "left", "right", "up"], 4,
                        (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
                    )
                    self.remote_sprites[pid] = anim
                # Switch animation based on remote direction
                dir_name = str(player.get("direction", "DOWN")).lower()
                if dir_name in ("up", "down", "left", "right"):
                    anim.switch(dir_name)
                anim.update_pos(Position(player["x"], player["y"]))
                if player.get("moving", False):
                    anim.update(dt)
                else:
                    anim.accumulator = 0  # hold first frame when idle
                cam = self.game_manager.player.camera
                anim.draw(screen, cam)
            # Remove stale sprites
            for stale_id in existing_ids - current_ids:
                self.remote_sprites.pop(stale_id, None)

        self.backpack_button.draw(screen)
        self.setting_button.draw(screen)
        self.navigation_button.draw(screen)
        if self.backpack_overlay_visible:
            dark_surface = pg.Surface((GameSettings.SCREEN_WIDTH,GameSettings.SCREEN_HEIGHT))
            dark_surface.set_alpha(120)
            dark_surface.fill((0, 0, 0))
            screen.blit(dark_surface,(0,0))

            # Backpack menu size - change these values to resize the backpack overlay
            # Width: horizontal size of the menu (default: 740)
            # Height: vertical size of the menu (default: 460)
            backpack_overlay_width = 740
            backpack_overlay_height = 460
            backpack_overlay_x = (GameSettings.SCREEN_WIDTH- backpack_overlay_width)//2
            backpack_overlay_y = (GameSettings.SCREEN_HEIGHT- backpack_overlay_height)//2

            backpack_overlay_rect = pg.Rect(
            backpack_overlay_x, backpack_overlay_y, 
            backpack_overlay_width, backpack_overlay_height
            )
            pg.draw.rect(screen,(28, 28, 38), backpack_overlay_rect, border_radius=10)
            pg.draw.rect(screen,(120, 200, 255), backpack_overlay_rect,6, border_radius=10)            
            
            layout = self._backpack_layout or self._rebuild_backpack_layout()
            ITEM_SLOT_SIZE = layout["ITEM_SLOT_SIZE"]
            ITEM_PADDING = layout["ITEM_PADDING"]
            start_x = layout["start_x"]
            start_y = layout["start_y"]
            current_y = start_y

            monsters_list = self.game_manager.bag.monsters
            monster_header_surf = self.ui_font.render("Team (max 6):", True, (220, 240, 255))
            screen.blit(monster_header_surf, (start_x, current_y - 45))
            small_font = pg.font.Font(None, 30)

            for entry in layout["monster_slots"]:
                i = entry["index"]
                monster_data = monsters_list[i]
                slot_rect = entry["rect"]
                
                # Card background
                card_rect = slot_rect.inflate(230, 40)
                pg.draw.rect(screen, (42, 42, 56), card_rect, border_radius=8)
                pg.draw.rect(screen, (90, 150, 210), card_rect, 2, border_radius=8)
                if i == self.selected_monster_index:
                    pg.draw.rect(screen, (160, 220, 255), card_rect, 3, border_radius=8)
                
                # Slot and sprite
                pg.draw.rect(screen, (30, 30, 30), slot_rect, border_radius=6)
                monster_sprite = self.load_sprite(monster_data["sprite_path"], ITEM_SLOT_SIZE)
                screen.blit(monster_sprite, slot_rect.topleft)
                    
                name_surf = small_font.render(monster_data["name"], True, (240, 240, 240))
                name_x = slot_rect.x + ITEM_SLOT_SIZE + 12
                name_y = slot_rect.y - 6
                screen.blit(name_surf, (name_x, name_y))
                
                hp_ratio = monster_data["hp"] / monster_data["max_hp"]
                bar_width = 120
                bar_height = 10
                bar_x = slot_rect.x + ITEM_SLOT_SIZE + 12
                bar_y = slot_rect.y + 22
                
                pg.draw.rect(screen, (0, 0, 0), (bar_x, bar_y, bar_width, bar_height))
                pg.draw.rect(screen, (0, 255, 0), (bar_x, bar_y, bar_width * hp_ratio, bar_height))
                
                hp_text = f"HP: {monster_data['hp']}/{monster_data['max_hp']}"
                hp_surf = small_font.render(hp_text, True, (220, 240, 255))
                screen.blit(hp_surf, (bar_x, bar_y + bar_height + 4))

                # Extra combat stats for clarity
                element_text = small_font.render(f"Type: {monster_data.get('element', 'Neutral')}", True, (170, 230, 255))
                atk_text = small_font.render(f"ATK {monster_data.get('attack', monster_data.get('damage', 10))}+{monster_data.get('bonus_attack', 0)}", True, (255, 230, 120))
                def_text = small_font.render(f"DEF {monster_data.get('defense', 0)}+{monster_data.get('bonus_defense', 0)}", True, (180, 255, 180))
                screen.blit(element_text, (bar_x + 140, bar_y - 2))
                screen.blit(atk_text, (bar_x + 140, bar_y + 18))
                screen.blit(def_text, (bar_x + 140, bar_y + 38))
            
            if len(monsters_list) > 6:
                overflow_text = self.ui_font.render(f"{len(monsters_list)-6} more in storage (team cap 6)", True, (255, 180, 120))
                screen.blit(overflow_text, (start_x, current_y + (len(layout["monster_slots"])+1) * (ITEM_SLOT_SIZE + ITEM_PADDING)))
            
            # Evolution buttons are stored separately to keep the layout reusable
            for ev in layout["evolve_buttons"]:
                idx = ev["index"]
                ev_rect = ev["rect"]
                can_evolve = self._can_evolve(idx)
                button_color = (0, 170, 80) if can_evolve else (70, 70, 70)
                pg.draw.rect(screen, button_color, ev_rect, border_radius=4)
                label = small_font.render("Evolve", True, (0, 0, 0))
                label_x = ev_rect.x + (ev_rect.width - label.get_width()) // 2
                label_y = ev_rect.y + (ev_rect.height - label.get_height()) // 2
                screen.blit(label, (label_x, label_y))

            current_y = layout["items_start_y"]
            item_header_surf = self.ui_font.render("Items:", True, (220, 240, 255))
            screen.blit(item_header_surf, (start_x, current_y - 36))

            items_list = self.game_manager.bag.items 

            for entry in layout["item_slots"]:
                j = entry["index"]
                item_data = items_list[j]
                slot_rect = entry["rect"]

                pg.draw.rect(screen, (42, 42, 56), slot_rect, border_radius=8) 
                
                item_sprite = self.load_sprite(item_data["sprite_path"], ITEM_SLOT_SIZE)
                screen.blit(item_sprite, slot_rect.topleft)
                    
                quantity_text = f"x{item_data['count']}"
                quantity_surf = self.ui_font.render(quantity_text, True, (255, 230, 120))
                
                text_x = slot_rect.x + ITEM_SLOT_SIZE - quantity_surf.get_width() - 5
                text_y = slot_rect.y + ITEM_SLOT_SIZE - quantity_surf.get_height() - 5
                
                screen.blit(quantity_surf, (text_x, text_y))
            # Hint text for item usage
            hint = self.ui_font.render("Click item to use on selected monster | Click Evolve when ready", True, (220, 240, 255))
            screen.blit(hint, (start_x, current_y + 140))
            self.backpack_overlay_close_button.draw(screen)

        elif self.shop_overlay_visible:
            # Draw dark overlay background
            dark_surface = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
            dark_surface.set_alpha(120)
            dark_surface.fill((0, 0, 0))
            screen.blit(dark_surface, (0, 0))
            
            # Draw shop overlay panel
            shop_overlay_rect = pg.Rect(
                self.shop_overlay_x, self.shop_overlay_y,
                self.shop_overlay_width, self.shop_overlay_height
            )
            pg.draw.rect(screen, (255, 165, 0), shop_overlay_rect)
            pg.draw.rect(screen, (158, 101, 0), shop_overlay_rect, 15)
            
            # Draw close button
            self.shop_overlay_close_button.draw(screen)
            
            # Draw Buy/Sell tabs
            self.shop_buy_button.draw(screen)
            self.shop_sell_button.draw(screen)
            
            # Draw tab labels
            buy_text = self.ui_font.render("Buy", True, (0, 0, 0) if self.shop_mode == "buy" else (150, 150, 150))
            sell_text = self.ui_font.render("Sell", True, (0, 0, 0) if self.shop_mode == "sell" else (150, 150, 150))
            screen.blit(buy_text, (self.shop_overlay_x + 80, self.shop_overlay_y + 60))
            screen.blit(sell_text, (self.shop_overlay_x + 210, self.shop_overlay_y + 60))
            
            # Draw coins display
            coins_text = self.ui_font.render(f"Coins: {self.game_manager.bag.coins}", True, (255, 255, 0))
            screen.blit(coins_text, (self.shop_overlay_x + 400, self.shop_overlay_y + 60))
            
            # Draw items list
            self._draw_shop_items(screen)
        
        elif self.setting_overlay_visible:
            self.setting_overlay_visible = True
            self.backpack_overlay_visible = False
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
            screen.blit(self.mute_text_surf, self.mute_text_rect)
            screen.blit(self.volume_text_surf, self.volume_text_rect)
                
            self.overlay_back_button.draw(screen)
            self.save_button.draw(screen)
            self.load_button.draw(screen)
            self.volume_slider.draw(screen)            
        
        if self.navigation_panel_visible:
            self._draw_navigation_panel(screen)

        # Minimap overlay (drawn above world/UI)
        self._draw_minimap(screen)

        if self.on_pokemon_bush:
            message_text = self.bush_font.render("Press b to catch Pokemon!", True, (255, 255, 0))
            text_rect = message_text.get_rect(center=(GameSettings.SCREEN_WIDTH // 2, 100))
            screen.blit(message_text, text_rect)
    
    def _draw_shop_items(self, screen: pg.Surface) -> None:
        """Draw the shop items list with scrolling support"""
        ITEM_SLOT_SIZE = 64
        ITEM_PADDING = 20
        start_x = self.shop_overlay_x + ITEM_PADDING
        start_y = self.shop_overlay_y + 120
        item_height = ITEM_SLOT_SIZE + ITEM_PADDING
        visible_items = (self.shop_overlay_height - 140) // item_height
        
        if self.shop_mode == "buy":
            items_to_show = self.shop_items
        else:
            # Show items from backpack (exclude Coins)
            items_to_show = []
            for item in self.game_manager.bag.items:
                # Skip "Coins" item since we have a dedicated coins field
                if item["name"] == "Coins":
                    continue
                shop_item: ShopItem = {
                    "name": item["name"],
                    "price": self._get_sell_price(item["name"]),
                    "sprite_path": item["sprite_path"],
                    "count": item["count"]
                }
                items_to_show.append(shop_item)
        
        # Apply scroll offset
        display_items = items_to_show[self.shop_scroll_offset:self.shop_scroll_offset + visible_items]
        
        for i, item_data in enumerate(display_items):
            slot_y = start_y + i * item_height
            
            # Draw item slot
            slot_rect = pg.Rect(start_x, slot_y, self.shop_overlay_width - 2 * ITEM_PADDING - 100, ITEM_SLOT_SIZE)
            pg.draw.rect(screen, (80, 50, 20), slot_rect, border_radius=5)
            
            # Draw item sprite
            item_sprite = self.load_sprite(item_data["sprite_path"], ITEM_SLOT_SIZE)
            screen.blit(item_sprite, (start_x + 10, slot_y + 2))
            
            # Draw item name
            name_text = self.ui_font.render(item_data["name"], True, (255, 255, 255))
            screen.blit(name_text, (start_x + ITEM_SLOT_SIZE + 20, slot_y + 10))
            
            # Draw price
            price_text = self.ui_font.render(f"Price: {item_data['price']}", True, (255, 255, 0))
            screen.blit(price_text, (start_x + ITEM_SLOT_SIZE + 20, slot_y + 40))
            
            # Draw count (for sell mode)
            if self.shop_mode == "sell":
                count_text = self.ui_font.render(f"x{item_data['count']}", True, (255, 255, 255))
                screen.blit(count_text, (start_x + 300, slot_y + 25))
            
            # Draw buy/sell button for this item
            button_x = self.shop_overlay_x + self.shop_overlay_width - 120
            button_rect = pg.Rect(button_x, slot_y + 10, 100, 40)
            
            # Check if player can afford (buy mode) or has item (sell mode)
            can_afford = False
            if self.shop_mode == "buy":
                can_afford = self.game_manager.bag.coins >= item_data["price"]
                button_color = (0, 200, 0) if can_afford else (100, 100, 100)
            else:
                can_afford = item_data["count"] > 0
                button_color = (0, 200, 0) if can_afford else (100, 100, 100)
            
            pg.draw.rect(screen, button_color, button_rect, border_radius=5)
            action_text = self.ui_font.render("Buy" if self.shop_mode == "buy" else "Sell", True, (255, 255, 255))
            text_x = button_x + (100 - action_text.get_width()) // 2
            text_y = slot_y + 10 + (40 - action_text.get_height()) // 2
            screen.blit(action_text, (text_x, text_y))
            
            # Note: Click handling is done in update method to avoid multiple calls
    
    def _get_sell_price(self, item_name: str) -> int:
        """Get the sell price for an item (based on shop buy price * 0.5, max 110% of that)"""
        # Find item in shop inventory
        for shop_item in self.shop_items:
            if shop_item["name"] == item_name:
                base_sell_price = shop_item["price"] // 2  # 50% of buy price
                max_sell_price = int(base_sell_price * 1.1)  # 110% of base sell price
                return max_sell_price
        return 10  # Default price if not found
    
    def _buy_item(self, shop_item: ShopItem) -> None:
        """Buy an item from the shop"""
        if self.game_manager.bag.coins >= shop_item["price"]:
            # Remove coins
            self.game_manager.bag.remove_coins(shop_item["price"])
            
            # Add item to bag
            item: Item = {
                "name": shop_item["name"],
                "count": 1,
                "sprite_path": shop_item["sprite_path"]
            }
            self.game_manager.bag.add_item(item)
            Logger.info(f"Bought {shop_item['name']} for {shop_item['price']} coins")
        else:
            Logger.warning("Not enough coins!")
    
    def _sell_item(self, shop_item: ShopItem) -> None:
        """Sell an item to the shop"""
        # Check if player has the item
        player_item = None
        for item in self.game_manager.bag.items:
            if item["name"] == shop_item["name"] and item["count"] > 0:
                player_item = item
                break
        
        if player_item is None:
            Logger.warning("You don't have this item!")
            return
        
        # Get sell price (110% of recommended price)
        sell_price = self._get_sell_price(shop_item["name"])
        
        # Remove item from bag
        if self.game_manager.bag.remove_item(shop_item["name"], 1):
            # Add coins
            self.game_manager.bag.add_coins(sell_price)
            Logger.info(f"Sold {shop_item['name']} for {sell_price} coins")
        else:
            Logger.warning("Failed to sell item!")
    
    def _handle_shop_item_clicks(self) -> None:
        """Handle clicks on shop items"""
        if not self.shop_overlay_visible:
            return
        
        ITEM_SLOT_SIZE = 64
        ITEM_PADDING = 20
        start_x = self.shop_overlay_x + ITEM_PADDING
        start_y = self.shop_overlay_y + 120
        item_height = ITEM_SLOT_SIZE + ITEM_PADDING
        visible_items = (self.shop_overlay_height - 140) // item_height
        
        if self.shop_mode == "buy":
            items_to_show = self.shop_items
        else:
            items_to_show = []
            for item in self.game_manager.bag.items:
                # Skip "Coins" item since we have a dedicated coins field
                if item["name"] == "Coins":
                    continue
                shop_item: ShopItem = {
                    "name": item["name"],
                    "price": self._get_sell_price(item["name"]),
                    "sprite_path": item["sprite_path"],
                    "count": item["count"]
                }
                items_to_show.append(shop_item)
        
        display_items = items_to_show[self.shop_scroll_offset:self.shop_scroll_offset + visible_items]
        
        for i, item_data in enumerate(display_items):
            slot_y = start_y + i * item_height
            button_x = self.shop_overlay_x + self.shop_overlay_width - 120
            button_rect = pg.Rect(button_x, slot_y + 10, 100, 40)
            
            if button_rect.collidepoint(input_manager.mouse_pos) and input_manager.mouse_pressed(1):
                if self.shop_mode == "buy":
                    can_afford = self.game_manager.bag.coins >= item_data["price"]
                    if can_afford:
                        self._buy_item(item_data)
                else:
                    can_afford = item_data["count"] > 0
                    if can_afford:
                        self._sell_item(item_data)    

    # -----------------------------
    # Navigation helpers
    # -----------------------------
    def toggle_navigation_panel(self):
        self.navigation_panel_visible = not self.navigation_panel_visible
        if self.navigation_panel_visible:
            self._rebuild_navigation_places()

    def _rebuild_navigation_places(self):
        """Build a simple list of destinations on the current map."""
        places: list[dict] = []
        seen: set[tuple[str, tuple[int, int]]] = set()
        cmap = self.game_manager.current_map
        tile = GameSettings.TILE_SIZE
        player = self.game_manager.player
        player_tile = (
            int(player.position.x // tile), int(player.position.y // tile)
        ) if player else (0, 0)
        # Spawn point
        spawn_tile = (int(cmap.spawn.x // tile), int(cmap.spawn.y // tile))
        if ("Spawn point", spawn_tile) not in seen:
            places.append({"name": "Spawn point", "tile": spawn_tile})
            seen.add(("Spawn point", spawn_tile))
        # Teleporters as destinations
        from collections import defaultdict
        tp_groups: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for tp in cmap.teleporters:
            t_tile = (int(tp.pos.x // tile), int(tp.pos.y // tile))
            tp_groups[tp.destination].append(t_tile)
        for dest, tiles in tp_groups.items():
            # choose nearest teleport tile (Manhattan)
            best_tile = min(tiles, key=lambda t: abs(t[0] - player_tile[0]) + abs(t[1] - player_tile[1]))
            key = (f"To {dest}", best_tile)
            if key not in seen:
                places.append({"name": key[0], "tile": best_tile})
                seen.add(key)
        self.navigation_places = places
        self.navigation_item_rects = []
        self._build_navigation_panel_rect()

    def _build_navigation_panel_rect(self):
        item_h = 60  # Taller items for better look
        panel_w = 500  # Wider panel
        panel_h = 80 + item_h * max(1, len(self.navigation_places))  # Extra space for title
        panel_x = (GameSettings.SCREEN_WIDTH - panel_w) // 2
        panel_y = (GameSettings.SCREEN_HEIGHT - panel_h) // 2
        self.navigation_panel_rect = pg.Rect(panel_x, panel_y, panel_w, panel_h)
        # Precompute item rects
        self.navigation_item_rects = []
        for i, _ in enumerate(self.navigation_places):
            r = pg.Rect(panel_x + 20, panel_y + 70 + i * (item_h + 10), panel_w - 40, item_h)
            self.navigation_item_rects.append(r)

    def _update_navigation_panel_input(self):
        if not self.navigation_panel_visible:
            return
        if not self.navigation_item_rects:
            self._build_navigation_panel_rect()
        # Close with ESC key
        if input_manager.key_pressed(pg.K_ESCAPE):
            self.navigation_panel_visible = False
            return
        if input_manager.mouse_pressed(1):
            for idx, rect in enumerate(self.navigation_item_rects):
                if rect.collidepoint(input_manager.mouse_pos):
                    dest = self.navigation_places[idx]["tile"]
                    self._start_navigation(dest)
                    self.navigation_panel_visible = False
                    break

    def _start_navigation(self, dest_tile: tuple[int, int]) -> None:
        """Run BFS to find a path to dest_tile (tile coords) and start auto-move."""
        player = self.game_manager.player
        if player is None:
            return
        tile = GameSettings.TILE_SIZE
        start = (int(player.position.x // tile), int(player.position.y // tile))
        path_tiles = self._bfs_path(start, dest_tile)
        if not path_tiles:
            return
        # Convert tiles to pixel centers
        self.navigation_path_tiles = path_tiles
        self.navigation_path_pixels = [
            pg.Vector2(tx * tile + tile / 2, ty * tile + tile / 2)
            for tx, ty in path_tiles
        ]
        self.navigation_active = True
        player.auto_moving = False

    def _bfs_path(self, start: tuple[int, int], goal: tuple[int, int]) -> list[tuple[int, int]] | None:
        cmap = self.game_manager.current_map
        w, h = cmap.get_size_tiles()
        if not (0 <= goal[0] < w and 0 <= goal[1] < h):
            return None
        from collections import deque
        q = deque([start])
        visited = {start: None}
        dirs = [(1,0),(-1,0),(0,1),(0,-1)]
        while q:
            cur = q.popleft()
            if cur == goal:
                break
            for dx, dy in dirs:
                nx, ny = cur[0] + dx, cur[1] + dy
                if not (0 <= nx < w and 0 <= ny < h):
                    continue
                if (nx, ny) in visited:
                    continue
                if cmap.is_blocked_tile(nx, ny):
                    continue
                visited[(nx, ny)] = cur
                q.append((nx, ny))
        else:
            return None
        # Reconstruct
        path = []
        cur = goal
        while cur is not None:
            path.append(cur)
            cur = visited[cur]
        path.reverse()
        return path

    def _update_navigation_progress(self) -> None:
        """Trim the shown path based on player's closest position on the path (handles shortcuts)."""
        player = self.game_manager.player
        if player is None or not self.navigation_path_pixels or len(self.navigation_path_pixels) < 2:
            if not self.navigation_path_pixels:
                self.navigation_active = False
            return
        
        tile = GameSettings.TILE_SIZE
        # Player center
        px = player.position.x + tile / 2
        py = player.position.y + tile / 2
        threshold = tile * 0.8  # Distance threshold to consider "on the path"
        
        # Find the closest point on the path and which segment it's on
        best_dist = float('inf')
        best_index = 0  # Index of waypoint to keep (remove everything before this)
        
        # Check each segment of the path
        for i in range(len(self.navigation_path_pixels) - 1):
            p1 = self.navigation_path_pixels[i]
            p2 = self.navigation_path_pixels[i + 1]
            
            # Vector from p1 to p2
            seg_dx = p2.x - p1.x
            seg_dy = p2.y - p1.y
            seg_len_sq = seg_dx * seg_dx + seg_dy * seg_dy
            
            if seg_len_sq < 0.01:  # Very short segment, just check distance to point
                dist = ((p1.x - px)**2 + (p1.y - py)**2) ** 0.5
                if dist < best_dist:
                    best_dist = dist
                    best_index = i + 1  # Remove up to and including p1
            else:
                # Project player position onto the line segment
                # Vector from p1 to player
                to_player_dx = px - p1.x
                to_player_dy = py - p1.y
                
                # Project onto segment
                t = max(0, min(1, (to_player_dx * seg_dx + to_player_dy * seg_dy) / seg_len_sq))
                
                # Closest point on segment
                closest_x = p1.x + t * seg_dx
                closest_y = p1.y + t * seg_dy
                
                # Distance to closest point
                dist = ((closest_x - px)**2 + (closest_y - py)**2) ** 0.5
                
                if dist < best_dist:
                    best_dist = dist
                    # If close enough to this segment, remove waypoints up to the end of this segment
                    if dist <= threshold:
                        best_index = i + 2  # Remove up to and including p2 (i+1, so i+2 means keep from i+2 onwards)
                    else:
                        best_index = i + 1  # Not close enough, but track the closest segment
        
        # If player is close to any part of the path, clear everything up to that point
        if best_dist <= threshold and best_index > 0:
            # Remove all waypoints up to best_index
            num_to_remove = min(best_index, len(self.navigation_path_pixels))
            for _ in range(num_to_remove):
                if self.navigation_path_pixels:
                    self.navigation_path_pixels.pop(0)
                if self.navigation_path_tiles:
                    self.navigation_path_tiles.pop(0)
        
        # Check if reached destination
        if len(self.navigation_path_pixels) <= 1:
            self.navigation_active = False

    def _draw_world_path(self, screen: pg.Surface, camera: PositionCamera) -> None:
        """Draw navigation path with arrows on the main game view."""
        if not self.navigation_path_pixels or len(self.navigation_path_pixels) < 2:
            return
        
        # Convert world positions to screen positions
        screen_points = []
        for p in self.navigation_path_pixels:
            screen_pos = camera.transform_position(Position(p.x, p.y))
            screen_points.append(screen_pos)
        
        # Draw path line
        if len(screen_points) >= 2:
            pg.draw.lines(screen, (255, 165, 0), False, screen_points, 4)
            
            # Draw arrows along the path
            arrow_spacing = GameSettings.TILE_SIZE * 1.5  # Space arrows every 1.5 tiles
            arrow_size = GameSettings.TILE_SIZE * 0.3  # Arrow size relative to tile
            
            for i in range(len(screen_points) - 1):
                p1 = screen_points[i]
                p2 = screen_points[i + 1]
                
                # Calculate distance and direction
                dx = p2[0] - p1[0]
                dy = p2[1] - p1[1]
                dist = (dx**2 + dy**2)**0.5
                
                if dist > 0:
                    dx_norm = dx / dist
                    dy_norm = dy / dist
                    
                    # Draw arrows along this segment
                    num_arrows = max(1, int(dist / arrow_spacing))
                    for j in range(num_arrows):
                        t = (j + 1) / (num_arrows + 1)
                        arrow_x = int(p1[0] + dx * t)
                        arrow_y = int(p1[1] + dy * t)
                        
                        # Calculate arrow angle
                        angle = math.atan2(dy_norm, dx_norm)
                        
                        # Create arrow triangle
                        arrow_points = [
                            (arrow_x + int(arrow_size * math.cos(angle)), 
                             arrow_y + int(arrow_size * math.sin(angle))),  # Tip
                            (arrow_x + int(arrow_size * 0.6 * math.cos(angle + 2.5)), 
                             arrow_y + int(arrow_size * 0.6 * math.sin(angle + 2.5))),  # Left base
                            (arrow_x + int(arrow_size * 0.6 * math.cos(angle - 2.5)), 
                             arrow_y + int(arrow_size * 0.6 * math.sin(angle - 2.5))),  # Right base
                        ]
                        pg.draw.polygon(screen, (255, 100, 0), arrow_points)  # Darker orange for arrows

    def _draw_navigation_panel(self, screen: pg.Surface) -> None:
        if not self.navigation_panel_rect:
            self._build_navigation_panel_rect()
        
        # Draw dark overlay background (like backpack)
        dark_surface = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        dark_surface.set_alpha(120)
        dark_surface.fill((0, 0, 0))
        screen.blit(dark_surface, (0, 0))
        
        panel = self.navigation_panel_rect
        
        # Draw panel with backpack-style colors
        pg.draw.rect(screen, (28, 28, 38), panel, border_radius=10)
        pg.draw.rect(screen, (120, 200, 255), panel, 6, border_radius=10)
        
        # Draw title
        title_font = self.ui_font
        title_text = title_font.render("Locations", True, (220, 240, 255))
        title_x = panel.x + (panel.width - title_text.get_width()) // 2
        screen.blit(title_text, (title_x, panel.y + 20))
        
        # Draw location items as cards (like backpack monster cards)
        item_font = pg.font.Font(None, 32)
        mouse_pos = input_manager.mouse_pos
        
        for idx, place in enumerate(self.navigation_places):
            rect = self.navigation_item_rects[idx] if idx < len(self.navigation_item_rects) else None
            if rect is None:
                continue
            
            # Hover effect
            is_hovered = rect.collidepoint(mouse_pos)
            card_color = (50, 50, 65) if is_hovered else (42, 42, 56)
            border_color = (160, 220, 255) if is_hovered else (90, 150, 210)
            border_width = 3 if is_hovered else 2
            
            # Draw card background
            pg.draw.rect(screen, card_color, rect, border_radius=8)
            pg.draw.rect(screen, border_color, rect, border_width, border_radius=8)
            
            # Draw location name with icon-like indicator
            location_name = place["name"]
            txt = item_font.render(location_name, True, (240, 240, 240))
            screen.blit(txt, (rect.x + 20, rect.y + (rect.height - txt.get_height()) // 2))
            
            # Draw arrow indicator on the right
            arrow_text = item_font.render("→", True, (150, 200, 255))
            screen.blit(arrow_text, (rect.right - arrow_text.get_width() - 20, rect.y + (rect.height - arrow_text.get_height()) // 2))
        
        # Draw instruction text at bottom
        hint_font = pg.font.Font(None, 24)
        hint_text = hint_font.render("Click a location to navigate • ESC to close", True, (180, 200, 220))
        hint_x = panel.x + (panel.width - hint_text.get_width()) // 2
        screen.blit(hint_text, (hint_x, panel.bottom - 30))

    # -----------------------------
    # Minimap helpers
    # -----------------------------
    def _get_minimap_surfaces(self):
        """Return (small_surf, large_surf) for the current map, cached per map."""
        current_map = self.game_manager.current_map
        if current_map is None:
            return None, None
        #neg map aa dahin2 scale hiihees hamgaalah 
        map_name = current_map.path_name
        if map_name in self.minimap_cache:
            return self.minimap_cache[map_name]
        #Get the pre-rendered map surface and its width/height.
        base_surface = current_map.get_surface()
        base_w, base_h = base_surface.get_size()
        #Scale the surface to the desired size, avoid zero-size and use smoothscale for better quality. 
        def scaled_surface(max_size: int) -> pg.Surface:
            scale = min(max_size / base_w, max_size / base_h)
            scale = max(scale, 0.01)  # avoid zero-size
            size = (max(1, int(base_w * scale)), max(1, int(base_h * scale)))
            return pg.transform.smoothscale(base_surface, size)
        #Create small and large surfaces using the scaled_surface function.
        small = scaled_surface(self._minimap_small_max)
        large = scaled_surface(self._minimap_large_max)
        self.minimap_cache[map_name] = (small, large)
        return small, large
    #Update the minimap state when the player clicks on the minimap.
    def _update_minimap_state(self) -> None:
        """Handle clicking to toggle minimap size and store rects for drawing."""
        small, large = self._get_minimap_surfaces()
        if small is None:
            return

        # Small minimap position (top-left)
        self._minimap_small_rect = pg.Rect(
            8, 8, small.get_width(), small.get_height()
        )
        # Large minimap centered
        self._minimap_large_rect = pg.Rect(
            (GameSettings.SCREEN_WIDTH - large.get_width()) // 2,
            (GameSettings.SCREEN_HEIGHT - large.get_height()) // 2,
            large.get_width(),
            large.get_height()
        )
        # Handle minimap click to toggle expanded state
        if input_manager.mouse_pressed(1):
            if self.minimap_expanded:
                # Collapse on any click when expanded
                self.minimap_expanded = False
            else:
                # Expand on click on small minimap when collapsed
                if self._minimap_small_rect.collidepoint(input_manager.mouse_pos):
                    self.minimap_expanded = True
        # Draw the minimap based on expanded state
    def _draw_minimap(self, screen: pg.Surface) -> None:
        if self.game_manager.player is None:
            return
        # Get the small and large surfaces for the current map  
        small, large = self._get_minimap_surfaces()
        if small is None:
            return
        # Get the base surface for the current map
        base_surface = self.game_manager.current_map.get_surface()
        base_w, base_h = base_surface.get_size()
        # Draw the markers for the current map  
        def draw_marker(target_rect: pg.Rect, world_x: float, world_y: float, color: tuple[int, int, int], radius: int = 5):
            # Scale the world coordinates to the minimap coordinates
            scale_x = target_rect.width / base_w
            scale_y = target_rect.height / base_h
            # Draw the marker at the scaled coordinates
            marker_x = target_rect.x + world_x * scale_x
            marker_y = target_rect.y + world_y * scale_y
            pg.draw.circle(screen, color, (int(marker_x), int(marker_y)), radius)
        # Draw all the markers for the current map  
        def draw_all_markers(target_rect: pg.Rect):
            # Draw the player marker at the scaled coordinates
            if self.game_manager.player:
                px, py = self.game_manager.player.position.x, self.game_manager.player.position.y
                draw_marker(target_rect, px, py, (255, 0, 0), 6)
            # Enemy trainers (black)
            for enemy in self.game_manager.current_enemy_trainers:
                ex = getattr(enemy, "position", None).x if getattr(enemy, "position", None) else None
                ey = getattr(enemy, "position", None).y if getattr(enemy, "position", None) else None
                if ex is not None and ey is not None:
                    draw_marker(target_rect, ex, ey, (0, 0, 0), 6)
            # Sellers (blue)
            for seller in self.game_manager.current_sellers:
                sx = getattr(seller, "position", None).x if getattr(seller, "position", None) else None
                sy = getattr(seller, "position", None).y if getattr(seller, "position", None) else None
                if sx is not None and sy is not None:
                    draw_marker(target_rect, sx, sy, (40, 120, 255), 6)

        def draw_path(target_rect: pg.Rect):
            """Draw navigation path as an orange polyline with directional arrows on the minimap."""
            if not self.navigation_active or not self.navigation_path_pixels:
                return
            scale_x = target_rect.width / base_w
            scale_y = target_rect.height / base_h
            points = []
            for p in self.navigation_path_pixels:
                mx = target_rect.x + p.x * scale_x
                my = target_rect.y + p.y * scale_y
                points.append((int(mx), int(my)))
            if len(points) >= 2:
                # Draw the path line
                pg.draw.lines(screen, (255, 165, 0), False, points, 3)
                
                # Draw arrows along the path at regular intervals
                arrow_spacing = max(20, target_rect.width // 15)  # Adaptive spacing based on minimap size
                arrow_size = max(4, min(8, target_rect.width // 50))  # Adaptive arrow size
                
                for i in range(len(points) - 1):
                    p1 = points[i]
                    p2 = points[i + 1]
                    
                    # Calculate distance between points
                    dx = p2[0] - p1[0]
                    dy = p2[1] - p1[1]
                    dist = (dx**2 + dy**2)**0.5
                    
                    if dist > 0:
                        # Normalize direction
                        dx_norm = dx / dist
                        dy_norm = dy / dist
                        
                        # Draw arrows along this segment
                        num_arrows = max(1, int(dist / arrow_spacing))
                        for j in range(num_arrows):
                            t = (j + 1) / (num_arrows + 1)  # Position along segment (0 to 1)
                            arrow_x = int(p1[0] + dx * t)
                            arrow_y = int(p1[1] + dy * t)
                            
                            # Calculate arrow angle
                            angle = math.atan2(dy_norm, dx_norm)
                            
                            # Create arrow triangle pointing in direction of travel
                            arrow_points = [
                                (arrow_x + int(arrow_size * math.cos(angle)), 
                                 arrow_y + int(arrow_size * math.sin(angle))),  # Tip
                                (arrow_x + int(arrow_size * 0.6 * math.cos(angle + 2.5)), 
                                 arrow_y + int(arrow_size * 0.6 * math.sin(angle + 2.5))),  # Left base
                                (arrow_x + int(arrow_size * 0.6 * math.cos(angle - 2.5)), 
                                 arrow_y + int(arrow_size * 0.6 * math.sin(angle - 2.5))),  # Right base
                            ]
                            pg.draw.polygon(screen, (255, 100, 0), arrow_points)  # Slightly darker orange for arrows
            elif len(points) == 1:
                pg.draw.circle(screen, (255, 165, 0), points[0], 4)

        def draw_legend(basis_rect: pg.Rect):
            """Draw legend bar below the expanded minimap."""
            pad = 10
            bar_h = 36
            bar_w = basis_rect.width
            bar_x = basis_rect.x
            bar_y = min(GameSettings.SCREEN_HEIGHT - bar_h - pad, basis_rect.bottom + pad)
            legend_rect = pg.Rect(bar_x, bar_y, bar_w, bar_h)
            surf = pg.Surface((legend_rect.width, legend_rect.height), pg.SRCALPHA)
            surf.fill((0, 0, 0, 180))
            screen.blit(surf, legend_rect.topleft)

            # Legend items
            font = self.ui_font
            items = [
                ((255, 0, 0), "You"),
                ((0, 0, 0), "Enemy trainer"),
                ((40, 120, 255), "Seller"),
            ]
            cx = legend_rect.x + 12
            cy = legend_rect.y + legend_rect.height // 2
            for color, text in items:
                pg.draw.circle(screen, color, (cx, cy), 6)
                txt = font.render(text, True, (230, 230, 230))
                screen.blit(txt, (cx + 12, cy - txt.get_height() // 2))
                cx += 12 + txt.get_width() + 24

        if self.minimap_expanded and self._minimap_large_rect:
            # Orange overlay panel that contains map + legend
            pad = 12
            legend_h = 44
            overlay_x = max(8, self._minimap_large_rect.x - pad)
            overlay_y = max(8, self._minimap_large_rect.y - pad)
            overlay_w = self._minimap_large_rect.width + pad * 2
            overlay_h = (self._minimap_large_rect.height +
                         legend_h + pad * 3)  # pad above, between, below
            overlay_rect = pg.Rect(overlay_x, overlay_y, overlay_w, overlay_h)

            panel = pg.Surface((overlay_rect.width, overlay_rect.height), pg.SRCALPHA)
            panel.fill((255, 165, 0, 200))  # orange with slight transparency
            screen.blit(panel, overlay_rect.topleft)
            pg.draw.rect(screen, (158, 101, 0), overlay_rect, 3)  # darker border

            # Draw map inside panel (keep same position)
            screen.blit(large, self._minimap_large_rect.topleft)
            pg.draw.rect(screen, (255, 255, 255), self._minimap_large_rect, 2)
            draw_path(self._minimap_large_rect)
            draw_all_markers(self._minimap_large_rect)
            draw_legend(self._minimap_large_rect)
        elif self._minimap_small_rect:
            screen.blit(small, self._minimap_small_rect.topleft)
            pg.draw.rect(screen, (255, 255, 255), self._minimap_small_rect, 2)
            draw_path(self._minimap_small_rect)
            draw_all_markers(self._minimap_small_rect)