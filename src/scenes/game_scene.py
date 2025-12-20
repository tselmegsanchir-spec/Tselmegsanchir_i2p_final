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
from src.entities.evolver_npc import EvolverNPC
from typing import override, Dict, Tuple
from src.interface.components.chat_overlay import ChatOverlay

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
            from src.interface.components import ChatOverlay
            self.chat_overlay = ChatOverlay(
                send_callback=lambda text: self.online_manager.send_chat(text),
                get_messages_callback=lambda limit: self.online_manager.get_recent_chat(limit)
            )
        else:
            self.online_manager = None
            self.chat_overlay = None
        self.remote_sprites: dict[int, Animation] = {}
        self._chat_bubbles: Dict[int, Tuple[str, float]] = {}  # player_id -> (message, timestamp)
        self._last_chat_id_seen = 0
        self._speech_bubble_duration = 7.0  # Show speech bubbles for 5 seconds
        self._last_dt: float = 0.0  # Store dt for use in draw method
        
        # Chat notification bell
        self._chat_notification_visible = False
        self._chat_notification_timer = 0.0
        self._chat_notification_duration = 5.0  # Show for 5 seconds
        self._chat_bell_sprite: pg.Surface | None = None
        self._chat_bell_shaking_sprite: pg.Surface | None = None
        self._last_chat_message_id = 0  # Track last seen message ID
        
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
        backpack_back_button_y = self.backpack_overlay_y - 20  # Move X button to top

        self.backpack_overlay_close_button = Button(
        "UI/button_x.png", "UI/button_x_hover.png",
        backpack_back_button_x, backpack_back_button_y, 75, 75,
        lambda: self.close_backpack_overlay())
        
        # Track selection and clickable regions inside the backpack overlay
        self.selected_monster_index: int = 0
        self._backpack_layout: dict | None = None
        self.backpack_page_offset: int = 0  # Track current page (0, 2, 4 for pages 1, 2, 3)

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
        _ensure_item("Strength Potion", "ingame_ui/potion.png")
        _ensure_item("Defense Potion", "ingame_ui/potion.png")

    def _rebuild_backpack_layout(self) -> dict:
        """Compute slot rectangles for monsters and items to keep drawing/interaction in sync."""
        # Use the overlay dimensions for proper bounds
        overlay_width = 740
        overlay_height = 460
        overlay_x = (GameSettings.SCREEN_WIDTH - overlay_width) // 2
        overlay_y = (GameSettings.SCREEN_HEIGHT - overlay_height) // 2

        # Create a 2x1 grid for 2 Pokemon slots per page (pagination: 3 pages total, 2 pokemon each)
        PADDING = 15
        MONSTER_SLOT_SIZE = 120  # Larger slots since only 2 pokemon per page
        COLUMNS = 2
        ROWS = 1

        # Calculate available space for the 2 pokemon to share the overlay equally
        available_width = overlay_width - 2 * PADDING

        # Calculate spacing between slots (minimized to reduce empty space)
        slot_spacing_x = overlay_x
        slot_spacing_y = 0  # No vertical spacing needed for 1 row

        # Start position for the grid (center it better)
        start_x = overlay_x + PADDING + 100
        start_y = overlay_y + PADDING + 130  # Space for header

        layout = {
            "monster_slots": [],
            "item_slots": [],
            "evolve_buttons": [],
            "ITEM_SLOT_SIZE": MONSTER_SLOT_SIZE,
            "ITEM_PADDING": PADDING,
            "start_x": start_x,
            "start_y": start_y,
        }

        monsters_list = self.game_manager.bag.monsters
        if monsters_list:
            self.selected_monster_index = min(self.selected_monster_index, len(monsters_list) - 1)

        # Show only 2 pokemon per page based on backpack_page_offset
        monsters_per_page = 2
        for i in range(monsters_per_page):
            monster_index = self.backpack_page_offset + i
            col = i % COLUMNS
            row = i // COLUMNS

            slot_x = start_x + col * (MONSTER_SLOT_SIZE + slot_spacing_x)
            slot_y = start_y + row * (MONSTER_SLOT_SIZE + slot_spacing_y)

            # Ensure slots stay within overlay bounds
            max_x = overlay_x + overlay_width - MONSTER_SLOT_SIZE - PADDING - 20
            max_y = overlay_y + overlay_height - MONSTER_SLOT_SIZE - PADDING - 80
            
            slot_x = min(slot_x, max_x)
            slot_y = min(slot_y, max_y)

            slot_rect = pg.Rect(slot_x, slot_y, MONSTER_SLOT_SIZE, MONSTER_SLOT_SIZE)
            layout["monster_slots"].append({"rect": slot_rect, "index": monster_index})

            # Position evolve button to the right of the expanded card (card is slot + 200px inflation = 220px right edge from slot_x)
            # Card inflates by 100px on each side, so right edge is at slot_x + MONSTER_SLOT_SIZE + 100
            card_right_edge = slot_x + 2 * MONSTER_SLOT_SIZE - 31  
            evolve_button_x = min(card_right_edge + 14, overlay_x + overlay_width)  # 10px gap from card edge
            evolve_button_y = slot_y + MONSTER_SLOT_SIZE // 2 - 13
            ev_rect = pg.Rect(evolve_button_x - 100, evolve_button_y, 90, 26)
            layout["evolve_buttons"].append({"rect": ev_rect, "index": monster_index})

        # Add items section - positioned between Prev/Next buttons at the bottom
        item_slot_size = 55
        item_spacing = 40  # Increased spacing to prevent text overlap
        
        items_list = self.game_manager.bag.items
        ITEM_COLUMNS = 4
        
        # Position items at the bottom, between Prev and Next buttons
        # Pagination buttons are at: page_y = overlay_y + overlay_height - 95, btn_y = page_y + 25
        items_y = overlay_y + overlay_height - 70  # Same row as pagination buttons
        layout["items_start_y"] = items_y
        
        # Calculate total width needed for items and center them
        btn_width = 100
        prev_button_right = overlay_x + 20 + btn_width  # Right edge of Prev button
        next_button_left = overlay_x + overlay_width - btn_width - 20  # Left edge of Next button
        available_width = next_button_left - prev_button_right - 40  # 40px padding on sides
        
        # Center items horizontally between the buttons
        total_items_width = ITEM_COLUMNS * item_slot_size + (ITEM_COLUMNS - 1) * item_spacing
        items_start_x = prev_button_right + (available_width - total_items_width) // 2
        
        item_slot_index = 0
        for i, item in enumerate(items_list):
            if item.get("count", 0) <= 0:
                continue
            
            # Only show up to ITEM_COLUMNS items (single row)
            if item_slot_index >= ITEM_COLUMNS:
                break
                
            col = item_slot_index % ITEM_COLUMNS
            
            item_x = items_start_x + col * (item_slot_size + item_spacing)
            item_y = items_y
            
            item_rect = pg.Rect(item_x, item_y, item_slot_size, item_slot_size)
            layout["item_slots"].append({"rect": item_rect, "index": i})
            item_slot_index += 1

        self._backpack_layout = layout
        return layout
    
    def _can_evolve(self, monster_index: int) -> bool:
        """Check if a monster can evolve based on evolution chains."""
        from src.data.evolution_chains import get_evolution_data
        monsters = self.game_manager.bag.monsters
        if not (0 <= monster_index < len(monsters)):
            return False
        monster = monsters[monster_index]
        sprite_path = monster.get("sprite_path", "")
        
        # Check evolution chain
        evo_data = get_evolution_data(sprite_path)
        if not evo_data:
            return False
        
        # Check level requirement
        required_level = evo_data.get("level_requirement", monster.get("level", 1) + 1)
        return monster.get("level", 1) >= required_level
    
    def _evolve_monster(self, monster_index: int) -> None:
        """Apply evolution stats and sprite change when requirements are met using evolution chains."""
        from src.data.evolution_chains import get_evolution_data
        monsters = self.game_manager.bag.monsters
        if not (0 <= monster_index < len(monsters)):
            return
        monster = monsters[monster_index]
        sprite_path = monster.get("sprite_path", "")
        
        # Get evolution data from chain
        evo_data = get_evolution_data(sprite_path)
        if not evo_data:
            Logger.warning("No evolution data for this monster.")
            return
        if not self._can_evolve(monster_index):
            Logger.info("Level is too low to evolve this monster.")
            return
        
        # Apply evolution
        old_name = monster.get("name", "Unknown")
        monster["stage"] = monster.get("stage", 1) + 1
        monster["name"] = evo_data.get("name", old_name)
        monster["sprite_path"] = evo_data.get("next_sprite", sprite_path)
        monster["max_hp"] = monster.get("max_hp", monster.get("hp", 100)) + evo_data.get("hp_increase", 10)
        monster["hp"] = monster["max_hp"]  # Fully restore HP on evolution
        monster["attack"] = monster.get("attack", monster.get("damage", 10)) + evo_data.get("attack_increase", 5)
        monster["defense"] = monster.get("defense", 0) + evo_data.get("defense_increase", 3)
        monster.setdefault("bonus_attack", 0)
        monster.setdefault("bonus_defense", 0)
        Logger.info(f"{old_name} evolved into {monster['name']} successfully!")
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
    
    
    def _draw_speech_bubble(self, screen: pg.Surface, camera: PositionCamera, position: Position, text: str) -> None:
        """Draw a speech bubble above a player showing their chat message."""
        # Transform world position to screen position
        screen_pos = camera.transform_position(position)
        bubble_x = screen_pos[0]
        bubble_y = screen_pos[1] - GameSettings.TILE_SIZE - 10  # Above the player
        
        # Create font for speech bubble
        bubble_font = resource_manager.get_font("Minecraft.ttf", 18)
        
        # Calculate text size and bubble dimensions
        text_surf = bubble_font.render(text, True, (0, 0, 0))
        padding = 8
        bubble_width = text_surf.get_width() + padding * 2
        bubble_height = text_surf.get_height() + padding * 2
        
        # Center bubble above player
        bubble_x -= bubble_width // 2
        
        # Draw speech bubble background (white with border)
        bubble_rect = pg.Rect(bubble_x, bubble_y, bubble_width, bubble_height)
        pg.draw.rect(screen, (255, 255, 255), bubble_rect, border_radius=8)
        pg.draw.rect(screen, (0, 0, 0), bubble_rect, 2, border_radius=8)
        
        # Draw speech bubble tail (pointing down to player)
        tail_points = [
            (bubble_x + bubble_width // 2 - 5, bubble_y + bubble_height),
            (bubble_x + bubble_width // 2, bubble_y + bubble_height + 8),
            (bubble_x + bubble_width // 2 + 5, bubble_y + bubble_height),
        ]
        pg.draw.polygon(screen, (255, 255, 255), tail_points)
        pg.draw.polygon(screen, (0, 0, 0), tail_points, 2)
        
        # Draw text
        text_x = bubble_x + padding
        text_y = bubble_y + padding
        screen.blit(text_surf, (text_x, text_y))
    
    def _use_backpack_item(self, item_index: int) -> None:
        """Use Heal Potion on selected Pokemon in backpack. Other items are battle-only."""
        items = self.game_manager.bag.items
        if item_index >= len(items):
            return
        
        item = items[item_index]
        item_name = item.get("name", "")
        
        # Only Heal Potion can be used in backpack
        if item_name not in ("Heal Potion", "Potion"):
            Logger.info("This item can only be used during battles. Open Item menu in Fight.")
            return
        
        # Check if there's a selected Pokemon
        monsters = self.game_manager.bag.monsters
        if not monsters or self.selected_monster_index >= len(monsters):
            Logger.info("Please select a Pokemon first!")
            return
        
        selected_monster = monsters[self.selected_monster_index]
        
        # Apply healing
        if selected_monster.get("hp", 0) >= selected_monster.get("max_hp", 0):
            Logger.info(f"{selected_monster.get('name', 'Pokemon')}'s HP is already full!")
            return
        
        heal_amount = 40
        before = selected_monster.get("hp", 0)
        selected_monster["hp"] = min(selected_monster["max_hp"], before + heal_amount)
        healed = selected_monster["hp"] - before
        
        # Remove one item
        if self.game_manager.bag.remove_item(item_name, 1):
            Logger.info(f"Used {item_name}! {selected_monster.get('name', 'Pokemon')} recovered {healed} HP!")
        else:
            Logger.warning("Failed to use item!")

    def toggle_backpack_overlay(self):     
        self.backpack_overlay_visible = not self.backpack_overlay_visible   
        if self.backpack_overlay_visible:
            self.setting_overlay_visible = False
            
    @override
    def enter(self) -> None:
        sound_manager.play_bgm("We Wish You a Merry Christmas with Lyrics _ Christmas Carol & Song.mp3")
        if self.online_manager:
            self.online_manager.enter()
        
        # Sync the mute state with the sound manager when re-entering the scene
        self.toggle_audio_mute(sound_manager.is_muted)
        
        # Load chat notification bell images
        try:
            bell_path = "assets/images/notification/bell.png"
            self._chat_bell_sprite = pg.image.load(bell_path).convert_alpha()
            Logger.info(f"Loaded chat notification bell: {bell_path}")
            # Try to load shaking bell if it exists
            try:
                shaking_bell_path = "assets/images/notification/bell_shaking.png"
                self._chat_bell_shaking_sprite = pg.image.load(shaking_bell_path).convert_alpha()
                Logger.info(f"Loaded shaking bell: {shaking_bell_path}")
            except:
                # If shaking bell doesn't exist, use regular bell
                self._chat_bell_shaking_sprite = self._chat_bell_sprite
        except Exception as e:
            Logger.warning(f"Could not load chat notification bell: {e}")
            self._chat_bell_sprite = None
            self._chat_bell_shaking_sprite = None
        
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
        self._last_dt = dt  # Store dt for use in draw method

        # Check if chat is active - if so, block movement but allow UI scrolling
        chat_active = self.chat_overlay and self.chat_overlay.input_active
        
        # daraagiin map baigaag shalgah
        self.game_manager.try_switch_map()            
        
        # Update player and other data (skip if chat is active to prevent movement)
        # But allow scrolling keys (UP/DOWN/W/S) to work for UI elements
        if self.game_manager.player and not chat_active:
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
        
        # Skip other updates if chat is active
        if not chat_active:
            for enemy in self.game_manager.current_enemy_trainers:
                enemy.update(dt)
            for seller in self.game_manager.current_sellers:
                seller.update(dt)
            for evolver in self.game_manager.current_evolver_npcs:
                evolver.update(dt)
            
            # Check if player is near a seller and presses 'm' to open shop
            for seller in self.game_manager.current_sellers:
                if seller.detected and input_manager.key_pressed(pg.K_m):
                    Logger.info("Opening shop overlay")
                    self.show_shop_overlay()
                    break
        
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
            
            backpack_overlay_width = 740
            backpack_overlay_height = 460
            backpack_overlay_x = (GameSettings.SCREEN_WIDTH - backpack_overlay_width) // 2
            backpack_overlay_y = (GameSettings.SCREEN_HEIGHT - backpack_overlay_height) // 2
            
            if input_manager.mouse_pressed(1):
                mouse_pos = input_manager.mouse_pos
                
                # Check pagination buttons
                monsters_per_page = 2
                monsters_list = self.game_manager.bag.monsters
                total_pages = (len(monsters_list) + monsters_per_page - 1) // monsters_per_page if monsters_list else 1
                
                if total_pages > 1:
                    btn_width = 100
                    btn_height = 32
                    page_y = backpack_overlay_y + backpack_overlay_height - 95
                    btn_y = page_y + 25
                    
                    # Previous button
                    prev_enabled = self.backpack_page_offset > 0
                    prev_rect = pg.Rect(backpack_overlay_x + 20, btn_y, btn_width, btn_height)
                    if prev_enabled and prev_rect.collidepoint(mouse_pos):
                        self.backpack_page_offset = max(0, self.backpack_page_offset - monsters_per_page)
                        return
                    
                    # Next button
                    next_enabled = self.backpack_page_offset + monsters_per_page < len(monsters_list)
                    next_rect = pg.Rect(backpack_overlay_x + backpack_overlay_width - btn_width - 20, btn_y, btn_width, btn_height)
                    if next_enabled and next_rect.collidepoint(mouse_pos):
                        self.backpack_page_offset = min(len(monsters_list) - monsters_per_page, self.backpack_page_offset + monsters_per_page)
                        return
                
                # Select monster (only if slot has a Pokemon)
                for entry in layout["monster_slots"]:
                    if entry["rect"].collidepoint(mouse_pos) and entry["index"] < len(self.game_manager.bag.monsters):
                        self.selected_monster_index = entry["index"]
                        break
                # Trigger evolution if eligible
                for entry in layout["evolve_buttons"]:
                    if entry["rect"].collidepoint(mouse_pos) and entry["index"] < len(self.game_manager.bag.monsters) and self._can_evolve(entry["index"]):
                        self._evolve_monster(entry["index"])
                        break
                # Use item if clicked (only Heal Potion is usable in backpack)
                for entry in layout["item_slots"]:
                    item_index = entry["index"]
                    items = self.game_manager.bag.items
                    if item_index < len(items):
                        item = items[item_index]
                        item_name = item.get("name", "")
                        # Only Heal Potion can be used in backpack, others are battle-only
                        if item_name in ("Heal Potion", "Potion"):
                            # Check click with offset to match drawing position
                            adjusted_rect = entry["rect"].move(0, -50)
                            if adjusted_rect.collidepoint(mouse_pos) and item.get("count", 0) > 0:
                                self._use_backpack_item(item_index)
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
        
        # Check if chat is active - if so, block other inputs
        chat_active = self.chat_overlay and self.chat_overlay.input_active
        
        # Handle chat overlay toggle (C key) - only if chat is not active
        if self.chat_overlay and input_manager.key_pressed(pg.K_c) and not chat_active:
            self.chat_overlay.toggle()
            # Hide notification when chat is opened
            if self.chat_overlay.visible:
                self._chat_notification_visible = False
        
        # Update chat overlay and track speech bubbles
        if self.chat_overlay and self.online_manager:
            self.chat_overlay.update(dt)
            # Update speech bubbles - check for new messages and track them
            recent_messages = self.online_manager.get_recent_chat(10)
            current_time = time.time()
            
            # Check for new chat messages (not from self)
            if self.online_manager and self.online_manager.player_id >= 0:
                for msg in recent_messages:
                    msg_id = int(msg.get("id", 0))
                    player_id = int(msg.get("from", 0))
                    # If this is a new message from another player, show notification
                    if msg_id > self._last_chat_message_id and player_id != self.online_manager.player_id:
                        if not self.chat_overlay or not self.chat_overlay.visible:  # Only show notification if chat is closed
                            self._chat_notification_visible = True
                            self._chat_notification_timer = 0.0
                            Logger.info(f"New chat message from Player {player_id}, showing notification bell")
                        # Always update the last seen message ID, regardless of chat visibility
                        self._last_chat_message_id = max(self._last_chat_message_id, msg_id)
                
                for msg in recent_messages:
                    player_id = msg.get("from", 0)
                    msg_text = msg.get("text", "")
                    msg_time = msg.get("ts", current_time)
                    # Update or add speech bubble for this player
                    if player_id not in self._chat_bubbles or self._chat_bubbles[player_id][1] < msg_time:
                        self._chat_bubbles[player_id] = (msg_text, msg_time)
                
                # Remove expired speech bubbles (older than 5 seconds)
                expired_players = []
                for pid, (text, msg_time) in self._chat_bubbles.items():
                    if current_time - msg_time > self._speech_bubble_duration:
                        expired_players.append(pid)
                for pid in expired_players:
                    self._chat_bubbles.pop(pid, None)
        
        # Update chat notification timer
        if self._chat_notification_visible:
            self._chat_notification_timer += dt
            if self._chat_notification_timer >= self._chat_notification_duration:
                self._chat_notification_visible = False
                self._chat_notification_timer = 0.0
            # Hide notification if chat is opened
            if self.chat_overlay and self.chat_overlay.visible:
                self._chat_notification_visible = False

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
        for evolver in self.game_manager.current_evolver_npcs:
            evolver.draw(screen, camera)
        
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
                    anim.update(self._last_dt)  # Use stored dt
                else:
                    anim.accumulator = 0  # hold first frame when idle
                cam = self.game_manager.player.camera
                anim.draw(screen, cam)
                
                # Draw speech bubble above player if they have a recent message
                if pid in self._chat_bubbles:
                    msg_text, msg_time = self._chat_bubbles[pid]
                    current_time = time.time()
                    if current_time - msg_time <= self._speech_bubble_duration:
                        self._draw_speech_bubble(screen, cam, Position(player["x"], player["y"]), msg_text)
            
            # Remove stale sprites and their speech bubbles
            for stale_id in existing_ids - current_ids:
                self.remote_sprites.pop(stale_id, None)
                self._chat_bubbles.pop(stale_id, None)
        
        # Draw speech bubble for local player if they sent a message
        if self.game_manager.player and self.online_manager:
            local_player_id = self.online_manager.player_id
            if local_player_id in self._chat_bubbles:
                msg_text, msg_time = self._chat_bubbles[local_player_id]
                current_time = time.time()
                if current_time - msg_time <= self._speech_bubble_duration:
                    camera = self.game_manager.player.camera
                    self._draw_speech_bubble(screen, camera, self.game_manager.player.position, msg_text)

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
            screen.blit(monster_header_surf, (start_x, current_y - 105))
            
            # Display coins on the right side of the header
            coins_text = self.ui_font.render(f"Coins: {self.game_manager.bag.coins}", True, (255, 215, 0))
            coins_x = backpack_overlay_x + backpack_overlay_width - coins_text.get_width() - 30
            screen.blit(coins_text, (coins_x-100, current_y - 105))
            
            small_font = pg.font.Font(None, 30)  # Font for Pokemon card text
            item_font = pg.font.Font(None, 18)  # Smaller font for item text only

            for entry in layout["monster_slots"]:
                i = entry["index"]
                slot_rect = entry["rect"]

                # Check if monster exists at this index
                if i < len(monsters_list):
                    monster_data = monsters_list[i]

                    # Card background - expanded to fill available space (2 pokemon sharing overlay equally)
                    card_rect = slot_rect.inflate(200, 80)  # Larger card for pagination layout
                    pg.draw.rect(screen, (42, 42, 56), card_rect, border_radius=8)
                    pg.draw.rect(screen, (90, 150, 210), card_rect, 2, border_radius=8)
                    if i == self.selected_monster_index:
                        pg.draw.rect(screen, (160, 220, 255), card_rect, 3, border_radius=8)

                    # Slot and sprite
                    pg.draw.rect(screen, (30, 30, 30), slot_rect, border_radius=6)
                    monster_sprite = self.load_sprite(monster_data["sprite_path"], ITEM_SLOT_SIZE)
                    screen.blit(monster_sprite, slot_rect.topleft)

                    # Name
                    name_surf = small_font.render(monster_data["name"], True, (240, 240, 240))
                    name_x = card_rect.x + 10
                    name_y = card_rect.y + card_rect.height - 40
                    screen.blit(name_surf, (name_x, name_y))

                    # HP bar
                    hp_ratio = monster_data["hp"] / monster_data["max_hp"]
                    bar_width = card_rect.width - 20
                    bar_height = 8
                    bar_x = card_rect.x + 10
                    bar_y = card_rect.y + card_rect.height - 15

                    pg.draw.rect(screen, (0, 0, 0), (bar_x, bar_y, bar_width, bar_height))
                    pg.draw.rect(screen, (0, 255, 0), (bar_x, bar_y, bar_width * hp_ratio, bar_height))

                    # Stats (compact layout)
                    element_text = small_font.render(f"Lv.{monster_data.get('level', 1)} {monster_data.get('element', 'Neutral')[:3]}", True, (170, 230, 255))
                    screen.blit(element_text, (card_rect.x + 10, card_rect.y + 10))

                    # ATK/DEF in bottom right
                    atk_text = small_font.render(f"ATK {monster_data.get('attack', 10)}", True, (255, 230, 120))
                    def_text = small_font.render(f"DEF {monster_data.get('defense', 0)}", True, (180, 255, 180))
                    screen.blit(atk_text, (card_rect.x + card_rect.width - 300, card_rect.y + card_rect.height - 120))
                    screen.blit(def_text, (card_rect.x + card_rect.width - 300, card_rect.y + card_rect.height - 90))

                else:
                    # Empty slot - draw placeholder
                    pg.draw.rect(screen, (42, 42, 56), slot_rect, border_radius=8)
                    pg.draw.rect(screen, (70, 70, 70), slot_rect, 2, border_radius=8)

                    # Empty slot text
                    empty_text = small_font.render("Empty", True, (150, 150, 150))
                    text_x = slot_rect.x + (slot_rect.width - empty_text.get_width()) // 2
                    text_y = slot_rect.y + (slot_rect.height - empty_text.get_height()) // 2
                    screen.blit(empty_text, (text_x, text_y))
            
            # Evolution buttons - only show for slots with Pokemon
            for ev in layout["evolve_buttons"]:
                idx = ev["index"]
                if idx < len(monsters_list):  # Only show button if Pokemon exists
                    ev_rect = ev["rect"]
                    can_evolve = self._can_evolve(idx)
                    button_color = (0, 170, 80) if can_evolve else (70, 70, 70)
                    pg.draw.rect(screen, button_color, ev_rect, border_radius=4)
                    label = small_font.render("Evolve", True, (0, 0, 0))
                    label_x = ev_rect.x + (ev_rect.width - label.get_width()) // 2
                    label_y = ev_rect.y + (ev_rect.height - label.get_height()) // 2
                    screen.blit(label, (label_x, label_y))

            # Items section (positioned between Prev/Next buttons at bottom)
            items_list = self.game_manager.bag.items
            
            for entry in layout["item_slots"]:
                i = entry["index"]
                if i >= len(items_list):
                    continue
                item = items_list[i]
                
                # Skip items with 0 count (shouldn't happen due to layout filtering, but check anyway)
                if item.get("count", 0) <= 0:
                    continue
                
                item_rect = entry["rect"]
                
                # Item background with hover effect (check with offset to match drawing)
                item_name = item.get("name", "Unknown")
                adjusted_rect = item_rect.move(0, -50)
                is_hovered = adjusted_rect.collidepoint(input_manager.mouse_pos)
                # Only show hover effect for Heal Potion (usable in backpack)
                is_usable = item_name in ("Heal Potion", "Potion")
                if is_hovered and is_usable:
                    bg_color = (52, 52, 66)
                    border_color = (150, 200, 255)
                elif not is_usable:
                    bg_color = (30, 30, 40)  # Darker for battle-only items
                    border_color = (60, 60, 70)
                else:
                    bg_color = (42, 42, 56)
                    border_color = (90, 150, 210)
                
                pg.draw.rect(screen, bg_color, item_rect.move(0, -50), border_radius=6)
                pg.draw.rect(screen, border_color, item_rect.move(0, -50), 2, border_radius=6)
                
                # Item sprite
                try:
                    item_sprite = self.load_sprite(item.get("sprite_path", ""), 50)
                    sprite_x = item_rect.x + (item_rect.width - 50) // 2
                    sprite_y = item_rect.y - 50
                    screen.blit(item_sprite, (sprite_x, sprite_y))
                except:
                    # Fallback if sprite fails to load
                    pg.draw.rect(screen, (100, 100, 100), (item_rect.x + 5, item_rect.y + 5, 50, 50))
                
                # Item name (truncate if too long)
                display_name = item_name[:12] if len(item_name) > 12 else item_name
                name_surf = item_font.render(display_name, True, (240, 240, 240))
                item_count = item.get("count", 0)
                count_surf = item_font.render(f"x{item_count}", True, (255, 230, 120))
                
                # Center the text
                name_x = item_rect.x + (item_rect.width - name_surf.get_width()) // 2
                name_y = item_rect.y + item_rect.height - 50
                screen.blit(name_surf, (name_x, name_y))
                
                count_x = item_rect.x + (item_rect.width - count_surf.get_width()) // 2
                count_y = item_rect.y + item_rect.height - 60
                screen.blit(count_surf, (count_x, count_y))

            # Pagination info and buttons (similar to switch menu in fight_scene.py)
            monsters_per_page = 2
            total_pages = (len(monsters_list) + monsters_per_page - 1) // monsters_per_page if monsters_list else 1
            current_page = (self.backpack_page_offset // monsters_per_page) + 1
            
            # Page indicator
            page_text = f"Page {current_page}/{total_pages}"
            page_surface = self.ui_font.render(page_text, True, (200, 220, 255))
            page_x = backpack_overlay_x + 20
            page_y = backpack_overlay_y + backpack_overlay_height - 95
            screen.blit(page_surface, (page_x, page_y))
            
            # Previous/Next buttons
            if total_pages > 1:
                btn_width = 100
                btn_height = 32
                btn_y = page_y + 25
                
                # Previous button
                prev_enabled = self.backpack_page_offset > 0
                prev_color = (80, 150, 200) if prev_enabled else (50, 50, 60)
                prev_rect = pg.Rect(backpack_overlay_x + 20, btn_y, btn_width, btn_height)
                pg.draw.rect(screen, prev_color, prev_rect, border_radius=6)
                prev_text = self.ui_font.render("◀ Prev", True, (255, 255, 255) if prev_enabled else (120, 120, 120))
                prev_text_x = prev_rect.x + (btn_width - prev_text.get_width()) // 2
                prev_text_y = prev_rect.y + (btn_height - prev_text.get_height()) // 2
                screen.blit(prev_text, (prev_text_x, prev_text_y))
                
                # Next button
                next_enabled = self.backpack_page_offset + monsters_per_page < len(monsters_list)
                next_color = (80, 150, 200) if next_enabled else (50, 50, 60)
                next_rect = pg.Rect(backpack_overlay_x + backpack_overlay_width - btn_width - 20, btn_y, btn_width, btn_height)
                pg.draw.rect(screen, next_color, next_rect, border_radius=6)
                next_text = self.ui_font.render("Next ▶", True, (255, 255, 255) if next_enabled else (120, 120, 120))
                next_text_x = next_rect.x + (btn_width - next_text.get_width()) // 2
                next_text_y = next_rect.y + (btn_height - next_text.get_height()) // 2
                screen.blit(next_text, (next_text_x, next_text_y))

            # Footer hint
            hint_font = pg.font.Font(None, 24)
            hint_text = hint_font.render("Click Pokemon to select | Click Evolve when ready", True, (200, 220, 240))
            hint_y = backpack_overlay_y + backpack_overlay_height - 30
            screen.blit(hint_text, (start_x-100 , hint_y))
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
        
        # Draw chat overlay
        if self.chat_overlay:
            self.chat_overlay.draw(screen)
        
        # Draw chat notification bell (bottom-right corner) - drawn last to appear on top of everything
        if self._chat_notification_visible and self._chat_bell_sprite:
            # Position in bottom-right corner
            bell_size = 192  # Made 2x bigger again (was 96)
            bell_x = GameSettings.SCREEN_WIDTH - bell_size - 20
            bell_y = GameSettings.SCREEN_HEIGHT - bell_size - 20
            
            # Animate by slightly shaking (simple animation)
            shake_offset = 0
            if self._chat_notification_timer < 1.0:  # Shake for first second
                # Simple shake animation using sine wave
                shake_offset = math.sin(self._chat_notification_timer * 20) * 3
            
            # Scale bell sprite to desired size
            bell_surface = pg.transform.scale(self._chat_bell_sprite, (bell_size, bell_size))
            screen.blit(bell_surface, (bell_x + shake_offset, bell_y))
    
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
        item_h = 80  # Increased from 60 to 80 for bigger location entries
        panel_w = 700  # Increased from 500 to 700 (40% bigger)
        panel_h = 130 + item_h * max(1, len(self.navigation_places))  # Increased base height from 100 to 130 for hint text space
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

    def _is_tile_occupied_by_trainer(self, tile_x: int, tile_y: int) -> bool:
        """Check if a tile is occupied by an enemy trainer."""
        tile_size = GameSettings.TILE_SIZE
        for trainer in self.game_manager.current_enemy_trainers:
            trainer_tile_x = int(trainer.position.x // tile_size)
            trainer_tile_y = int(trainer.position.y // tile_size)
            if trainer_tile_x == tile_x and trainer_tile_y == tile_y:
                return True
        return False
    
    def _bfs_path(self, start: tuple[int, int], goal: tuple[int, int]) -> list[tuple[int, int]] | None:
        cmap = self.game_manager.current_map
        w, h = cmap.get_size_tiles()
        if not (0 <= goal[0] < w and 0 <= goal[1] < h):
            return None
        # Don't path to a goal that's occupied by an enemy trainer
        if self._is_tile_occupied_by_trainer(goal[0], goal[1]):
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
                # Check if tile is occupied by an enemy trainer
                if self._is_tile_occupied_by_trainer(nx, ny):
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
        title_font = pg.font.Font(None, 48)  # Increased from default 40 to 48 for bigger title
        title_text = title_font.render("Locations", True, (220, 240, 255))
        title_x = panel.x + (panel.width - title_text.get_width()) // 2
        screen.blit(title_text, (title_x, panel.y + 20))
        
        # Draw location items as cards (like backpack monster cards)
        item_font = pg.font.Font(None, 36)  # Increased from 32 to 36 for better readability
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
        
        # Draw instruction text at bottom with more space
        hint_font = pg.font.Font(None, 24)
        hint_text = hint_font.render("Click a location to navigate • ESC to close", True, (180, 200, 220))
        hint_x = panel.x + (panel.width - hint_text.get_width()) // 2
        screen.blit(hint_text, (hint_x, panel.bottom - 40))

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

        def draw_viewport_frame(target_rect: pg.Rect):
            """Draw a frame on the minimap showing what part of the screen is currently visible."""
            if self.game_manager.player is None:
                return
            
            # Get camera position
            camera = self.game_manager.player.camera
            
            # Calculate viewport bounds in world coordinates
            # The camera shows from (camera.x, camera.y) to (camera.x + SCREEN_WIDTH, camera.y + SCREEN_HEIGHT)
            viewport_world_x = camera.x
            viewport_world_y = camera.y
            viewport_world_width = GameSettings.SCREEN_WIDTH
            viewport_world_height = GameSettings.SCREEN_HEIGHT
            
            # Scale the viewport bounds to minimap coordinates
            scale_x = target_rect.width / base_w
            scale_y = target_rect.height / base_h
            
            # Calculate frame position and size on minimap
            frame_x = target_rect.x + viewport_world_x * scale_x
            frame_y = target_rect.y + viewport_world_y * scale_y
            frame_width = viewport_world_width * scale_x
            frame_height = viewport_world_height * scale_y
            
            # Only draw if frame is at least partially visible on minimap
            frame_rect = pg.Rect(int(frame_x), int(frame_y), int(frame_width), int(frame_height))
            if frame_rect.colliderect(target_rect):
                # Clip frame to minimap bounds
                clipped_x = max(frame_rect.x, target_rect.x)
                clipped_y = max(frame_rect.y, target_rect.y)
                clipped_right = min(frame_rect.right, target_rect.right)
                clipped_bottom = min(frame_rect.bottom, target_rect.bottom)
                clipped_width = clipped_right - clipped_x
                clipped_height = clipped_bottom - clipped_y
                
                # Draw frame rectangle (yellow border to show viewport)
                clipped_rect = pg.Rect(int(clipped_x), int(clipped_y), int(clipped_width), int(clipped_height))
                pg.draw.rect(screen, (255, 255, 0), clipped_rect, 2)  # Yellow border, 2px thick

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
            draw_viewport_frame(self._minimap_large_rect)  # Draw viewport frame
            draw_legend(self._minimap_large_rect)
        elif self._minimap_small_rect:
            screen.blit(small, self._minimap_small_rect.topleft)
            pg.draw.rect(screen, (255, 255, 255), self._minimap_small_rect, 2)
            draw_path(self._minimap_small_rect)
            draw_all_markers(self._minimap_small_rect)
            draw_viewport_frame(self._minimap_small_rect)  # Draw viewport frame