import pygame as pg
from pathlib import Path
from src.utils import load_sound, GameSettings

class SoundManager:
    def __init__(self):
        pg.mixer.init()
        pg.mixer.set_num_channels(GameSettings.MAX_CHANNELS)
        self.current_bgm_path = None
        self._bgm_positions: dict[str, float] = {}  # track -> last position in seconds
        self.is_muted : bool= False
        self.current_volume = pg.mixer.music.get_volume()
        
    def play_bgm(self, filepath: str, *, resume: bool = True):
        # Use pathlib to properly handle paths with special characters
        full_path = Path("assets/sounds") / filepath
        full_path_str = str(full_path)
        # If same track and already playing, keep going
        if resume and self.current_bgm_path == full_path_str:
            return
        try:
            # Save position of current track before switching
            if self.current_bgm_path:
                try:
                    pos_sec = max(0.0, pg.mixer.music.get_pos() / 1000.0)
                    self._bgm_positions[self.current_bgm_path] = pos_sec
                except Exception:
                    pass

            pg.mixer.music.load(full_path_str)
            pg.mixer.music.set_volume(self.current_volume)
            # Resume from last known position if available
            start_pos = 0.0
            if resume and full_path_str in self._bgm_positions:
                start_pos = self._bgm_positions.get(full_path_str, 0.0)
            try:
                pg.mixer.music.play(-1, start=start_pos)
            except TypeError:
                # Some formats may not support start; fallback to normal play
                pg.mixer.music.play(-1)
            self.current_bgm_path = full_path_str
        except pg.error as e:
            # Now, your console will tell you what is wrong!
            print("--- SOUND MANAGER ERROR ---")
            print(f"Could not load BGM file at: {full_path_str}")
            print(f"Pygame Error: {e}")
            print("---------------------------")
            #self.current_bgm.stop()
        #audio = load_sound(filepath)
        #audio.set_volume(GameSettings.AUDIO_VOLUME)
        #audio.play(-1)
        #self.current_bgm = audio
        
    def set_volume(self, volume: float)-> None:
        if volume < 0.0:
            volume =0.0
        if volume > 1.0:
            volume = 1.0
        self.current_volume = volume 
        try:
            pg.mixer.music.set_volume(volume)
        except pg.error as e:
            # Use your logger if you have one
            print(f"Cannot set volume: {e}")

    def pause_all(self):
        try:
            if self.current_bgm_path:
                pos_sec = max(0.0, pg.mixer.music.get_pos() / 1000.0)
                self._bgm_positions[self.current_bgm_path] = pos_sec
        except Exception:
            pass
        pg.mixer.pause()

    def resume_all(self):
        pg.mixer.unpause()
    
    def mute(self) -> None:
        pg.mixer.music.pause()
        self.is_muted = True

    def unmute(self) -> None:
        pg.mixer.music.unpause()
        self.is_muted = False
    def toggle_mute(self) ->None:
        if self.is_muted :
            self.unmute()
        else:
            self.mute()    
    def play_sound(self, filepath, volume=0.7):
        sound = load_sound(filepath)
        sound.set_volume(volume)
        sound.play()

    def stop_all_sounds(self):
        pg.mixer.stop()
        pg.mixer.music.stop()
        self.current_bgm_path = None
        self._bgm_positions.clear()