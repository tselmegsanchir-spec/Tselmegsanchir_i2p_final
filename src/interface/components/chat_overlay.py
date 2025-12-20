from __future__ import annotations
import pygame as pg
from typing import Callable, override
from .component import UIComponent
from src.core.services import input_manager, resource_manager
from src.utils import GameSettings


class ChatOverlay(UIComponent):
    """
    Chat overlay component for online multiplayer.
    Displays chat messages and allows sending new messages.
    """
    visible: bool
    input_text: str
    messages: list[dict]
    send_callback: Callable[[str], bool] | None
    get_messages_callback: Callable[[int], list[dict]] | None
    font: pg.font.Font
    input_font: pg.font.Font
    max_messages: int
    scroll_offset: int
    input_active: bool
    _pending_text: str  # Text to add from external source
    
    def __init__(
        self,
        send_callback: Callable[[str], bool] | None = None,
        get_messages_callback: Callable[[int], list[dict]] | None = None,
        x: int = 10,
        y: int = None,  # None means bottom of screen
        width: int = 400,
        height: int = 300,
    ):
        """
        Initialize chat overlay.
        
        Args:
            send_callback: Function to call when sending a message. Should return True if successful.
            get_messages_callback: Function to get recent messages. Takes limit parameter.
            x, y: Position of the chat overlay
            width, height: Size of the chat overlay
        """
        self.visible = False
        self.x = x
        # Position at bottom-left if y is None
        self.y = y if y is not None else GameSettings.SCREEN_HEIGHT - height - 10
        self.width = width
        self.height = height
        self._message_refresh_timer = 0.0  # Throttle message updates
        self.send_callback = send_callback
        self.get_messages_callback = get_messages_callback
        self.input_text = ""
        self.messages = []
        self.max_messages = 50
        self.scroll_offset = 0
        self.input_active = False
        self._pending_text = ""
        self._input_text_offset = 0  # For scrolling long input text
        
        # Load fonts
        self.font = resource_manager.get_font("Minecraft.ttf", 20)
        self.input_font = resource_manager.get_font("Minecraft.ttf", 24)
        
    def toggle(self) -> None:
        """Toggle chat overlay visibility"""
        self.visible = not self.visible
        if self.visible:
            self.input_active = True
        else:
            self.input_active = False
            self.input_text = ""
    
    def show(self) -> None:
        """Show chat overlay"""
        self.visible = True
        self.input_active = True
    
    def hide(self) -> None:
        """Hide chat overlay"""
        self.visible = False
        self.input_active = False
        self.input_text = ""
        self._pending_text = ""
    
    def add_text(self, text: str) -> None:
        """Add text to input (called externally when chat is active)"""
        if self.input_active:
            self._pending_text = text
    
    @override
    def update(self, dt: float) -> None:
        """Update chat overlay state"""
        if not self.visible:
            return
        
        # Refresh messages from callback (throttled to every 0.1 seconds for performance)
        old_message_count = len(self.messages)
        self._message_refresh_timer += dt
        if self._message_refresh_timer >= 0.1:
            if self.get_messages_callback:
                self.messages = self.get_messages_callback(self.max_messages)
                # If new messages arrived and we were at the bottom, stay at bottom
                if len(self.messages) > old_message_count and self.scroll_offset == 0:
                    # Already at bottom, stay there
                    pass
            self._message_refresh_timer = 0.0
        
        # Handle input - check for key presses
        if self.input_active:
            # Handle special keys
            if input_manager.key_pressed(pg.K_RETURN) or input_manager.key_pressed(pg.K_KP_ENTER):
                # Send message
                if self.input_text.strip() and self.send_callback:
                    self.send_callback(self.input_text.strip())
                    self.input_text = ""
            elif input_manager.key_pressed(pg.K_BACKSPACE):
                self.input_text = self.input_text[:-1]
            elif input_manager.key_pressed(pg.K_ESCAPE):
                self.hide()
            
            # Handle pending text (added externally)
            if self._pending_text:
                if len(self.input_text) < 200:
                    self.input_text += self._pending_text
                self._pending_text = ""
        
        # Handle scrolling (only when chat is active but not typing)
        if self.visible and not self.input_active:
            # Calculate how many messages can fit in the visible area
            message_area_height = self.height - 80
            line_height = 25
            max_visible_lines = message_area_height // line_height
            
            # Calculate maximum scroll offset (how many messages we have beyond what fits)
            max_scroll = max(0, len(self.messages) - max_visible_lines)
            
            # Handle scrolling up (show older messages)
            if input_manager.key_pressed(pg.K_UP) or input_manager.key_pressed(pg.K_w):
                self.scroll_offset = min(max_scroll, self.scroll_offset + 1)
            # Handle scrolling down (show newer messages)
            if input_manager.key_pressed(pg.K_DOWN) or input_manager.key_pressed(pg.K_s):
                self.scroll_offset = max(0, self.scroll_offset - 1)
    
    @override
    def draw(self, screen: pg.Surface) -> None:
        """Draw chat overlay"""
        if not self.visible:
            return
        
        # Draw semi-transparent background (more opaque)
        overlay = pg.Surface((self.width, self.height))
        overlay.set_alpha(240)  # More opaque (was 200)
        overlay.fill((30, 30, 45))  # Slightly brighter
        screen.blit(overlay, (self.x, self.y))
        
        # Draw border
        pg.draw.rect(screen, (100, 100, 120), (self.x, self.y, self.width, self.height), 3)
        
        # Draw title
        title_surf = self.font.render("Chat (Press ESC to close)", True, (220, 220, 255))
        screen.blit(title_surf, (self.x + 10, self.y + 10))
        
        # Draw messages area
        message_area_y = self.y + 40
        message_area_height = self.height - 80  # Leave room for input
        message_area_rect = pg.Rect(self.x + 5, message_area_y, self.width - 10, message_area_height)
        
        # Draw messages (with scrolling)
        # Calculate how many messages can fit
        line_height = 25
        max_visible_lines = message_area_height // line_height
        
        # Calculate which messages to show based on scroll offset
        # scroll_offset = 0 means showing the newest messages (at bottom)
        # Higher scroll_offset means showing older messages (scrolling up)
        total_messages = len(self.messages)
        start_index = max(0, total_messages - max_visible_lines - self.scroll_offset)
        end_index = total_messages - self.scroll_offset
        
        visible_messages = self.messages[start_index:end_index] if end_index > 0 else []
        
        y_offset = 0
        
        for msg in visible_messages:
            if y_offset + line_height > message_area_height:
                break
            
            # Format message: "Player X: message text"
            player_id = msg.get("from", 0)
            text = msg.get("text", "")
            msg_text = f"Player {player_id}: {text}"
            
            # Truncate if too long
            max_width = self.width - 30
            msg_surf = self.font.render(msg_text, True, (200, 200, 220))
            if msg_surf.get_width() > max_width:
                # Truncate text
                while len(msg_text) > 0 and self.font.size(msg_text)[0] > max_width:
                    msg_text = msg_text[:-1]
                msg_text = msg_text[:-3] + "..."
                msg_surf = self.font.render(msg_text, True, (200, 200, 220))
            
            screen.blit(msg_surf, (self.x + 15, message_area_y + y_offset))
            y_offset += line_height
        
        # Draw input area
        input_y = self.y + self.height - 35
        input_rect = pg.Rect(self.x + 10, input_y, self.width - 20, 25)
        
        # Draw input background
        pg.draw.rect(screen, (40, 40, 50), input_rect)
        pg.draw.rect(screen, (150, 150, 170), input_rect, 2)
        
        # Draw input text with scrolling support for long text
        max_input_width = input_rect.width - 10
        padding = 5
        
        # Build display text with cursor
        if self.input_active:
            display_text = self.input_text + "|"
        else:
            display_text = self.input_text
        
        # Check if text fits
        text_width = self.input_font.size(display_text)[0]
        
        # If text is too long, show the end portion (where cursor is)
        if text_width > max_input_width:
            # Start from the end and work backwards to find what fits
            # We want to show the end of the text (where user is typing)
            start_idx = 0
            test_text = display_text
            
            # Remove characters from the beginning until it fits
            while len(test_text) > 0 and self.input_font.size(test_text)[0] > max_input_width:
                test_text = test_text[1:]
                start_idx += 1
            
            display_text = test_text
            input_surf = self.input_font.render(display_text, True, (255, 255, 255))
        else:
            input_surf = self.input_font.render(display_text, True, (255, 255, 255))
        
        screen.blit(input_surf, (input_rect.x + padding, input_rect.y + 2))
        
        # Draw hint
        if self.input_active:
            hint_text = "Press ENTER to send, ESC to close"
        else:
            # Show scroll hint when not typing
            total_messages = len(self.messages)
            max_visible_lines = message_area_height // line_height
            if total_messages > max_visible_lines:
                hint_text = f"UP/DOWN to scroll ({self.scroll_offset + max_visible_lines}/{total_messages} messages) | C to type"
            else:
                hint_text = "Press C to type, ESC to close"
        hint_surf = self.font.render(hint_text, True, (150, 150, 150))
        screen.blit(hint_surf, (self.x + 10, input_y - 20))

