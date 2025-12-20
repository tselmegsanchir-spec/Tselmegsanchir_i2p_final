import pygame as pg

from src.utils import GameSettings, Logger
from .services import scene_manager, input_manager

from src.scenes.menu_scene import MenuScene
from src.scenes.game_scene import GameScene
from src.scenes.setting_scene import SettingScene
from src.scenes.fight_scene import FightScene
from src.scenes.catch_pokemon import CatchPokemonScene
from src.scenes.evolution_scene import ConversationScene, EvolutionResultScene
class Engine:

    screen: pg.Surface              # Screen Display of the Game
    clock: pg.time.Clock            # Clock for FPS control
    running: bool                   # Running state of the game

    def __init__(self):
        Logger.info("Initializing Engine")

        pg.init()

        self.screen = pg.display.set_mode((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        self.clock = pg.time.Clock()
        self.running = True

        pg.display.set_caption(GameSettings.TITLE)

        scene_manager.register_scene("menu", MenuScene())
        scene_manager.register_scene("game", GameScene())
        scene_manager.register_scene("setting", SettingScene())
        scene_manager.register_scene("fight", FightScene())
        scene_manager.register_scene("catch", CatchPokemonScene())
        scene_manager.register_scene("conversation", ConversationScene())
        scene_manager.register_scene("evolution_result", EvolutionResultScene())
        '''
        [TODO HACKATHON 5]
        Register the setting scene here
        '''
        scene_manager.change_scene("menu")


    def run(self):
        Logger.info("Running the Game Loop ...")

        while self.running:
            dt = self.clock.tick(GameSettings.FPS) / 1000.0
            self.handle_events()
            self.update(dt)
            self.render()

    def handle_events(self):
        input_manager.reset()
        # Check if chat is active in game scene
        game_scene = scene_manager._scenes.get("game")
        chat_active = False
        if game_scene and hasattr(game_scene, "chat_overlay") and game_scene.chat_overlay:
            chat_active = game_scene.chat_overlay.input_active
        
        events = pg.event.get()
        for event in events:
            if event.type == pg.QUIT:
                self.running = False
            # Handle text input for chat before input_manager processes it
            if chat_active and event.type == pg.KEYDOWN:
                if event.unicode and event.unicode.isprintable():
                    # Let chat handle printable characters (including 'c' when chat is active)
                    # Only block special keys that shouldn't be typed
                    # Allow UP/DOWN/W/S keys to pass through for scrolling
                    if event.key not in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_BACKSPACE, pg.K_ESCAPE, 
                                        pg.K_UP, pg.K_DOWN, pg.K_w, pg.K_s):
                        if game_scene and game_scene.chat_overlay:
                            game_scene.chat_overlay.add_text(event.unicode)
                        continue  # Don't pass to input_manager
            # Always pass events to input_manager (including scrolling keys)
            input_manager.handle_events(event)

    def update(self, dt: float):
        scene_manager.update(dt)

    def render(self):
        self.screen.fill((0, 0, 0))     # Make sure the display is cleared
        scene_manager.draw(self.screen) # Draw the current scene
        pg.display.flip()               # Render the display
