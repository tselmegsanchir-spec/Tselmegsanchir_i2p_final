"""
Evolution chain definitions for Pokemon.
Each chain defines the evolution path: sprite_path -> next_sprite_path -> ...
"""
from typing import Dict, List

# Evolution chains: maps sprite_path to next evolution sprite_path
EVOLUTION_CHAINS: Dict[str, Dict[str, any]] = {
    # Chain 1: menusprite1 -> menusprite2 -> menusprite3
    "menu_sprites/menusprite1.png": {
        "next_sprite": "menu_sprites/menusprite2.png",
        "name": "Pikachu Stage 2",
        "hp_increase": 20,
        "attack_increase": 5,
        "defense_increase": 4,
        "level_requirement": 8,
    },
    "menu_sprites/menusprite2.png": {
        "next_sprite": "menu_sprites/menusprite3.png",
        "name": "Pikachu Stage 3",
        "hp_increase": 25,
        "attack_increase": 6,
        "defense_increase": 5,
        "level_requirement": 12,
    },
    "menu_sprites/menusprite3.png": None,  # Final stage, no more evolution
    
    # Chain 2: menusprite4 -> menusprite7 -> menusprite8 -> menusprite9
    "menu_sprites/menusprite4.png": {
        "next_sprite": "menu_sprites/menusprite7.png",
        "name": "Venusaur Stage 2",
        "hp_increase": 22,
        "attack_increase": 5,
        "defense_increase": 6,
        "level_requirement": 10,
    },
    "menu_sprites/menusprite7.png": {
        "next_sprite": "menu_sprites/menusprite8.png",
        "name": "Venusaur Stage 3",
        "hp_increase": 24,
        "attack_increase": 6,
        "defense_increase": 7,
        "level_requirement": 14,
    },
    "menu_sprites/menusprite8.png": {
        "next_sprite": "menu_sprites/menusprite9.png",
        "name": "Venusaur Stage 4",
        "hp_increase": 26,
        "attack_increase": 7,
        "defense_increase": 8,
        "level_requirement": 18,
    },
    "menu_sprites/menusprite9.png": None,  # Final stage
    
    # Chain 3: menusprite12 -> menusprite13 -> menusprite14
    "menu_sprites/menusprite12.png": {
        "next_sprite": "menu_sprites/menusprite13.png",
        "name": "Charizard Stage 2",
        "hp_increase": 28,
        "attack_increase": 7,
        "defense_increase": 6,
        "level_requirement": 12,
    },
    "menu_sprites/menusprite13.png": {
        "next_sprite": "menu_sprites/menusprite14.png",
        "name": "Charizard Stage 3",
        "hp_increase": 30,
        "attack_increase": 8,
        "defense_increase": 7,
        "level_requirement": 16,
    },
    "menu_sprites/menusprite14.png": None,  # Final stage
    
    # Chain 4: menusprite15 -> menusprite16
    "menu_sprites/menusprite15.png": {
        "next_sprite": "menu_sprites/menusprite16.png",
        "name": "Gengar Stage 2",
        "hp_increase": 25,
        "attack_increase": 8,
        "defense_increase": 7,
        "level_requirement": 14,
    },
    "menu_sprites/menusprite16.png": None,  # Final stage
}

def get_evolution_data(sprite_path: str) -> Dict[str, any] | None:
    """Get evolution data for a given sprite path."""
    return EVOLUTION_CHAINS.get(sprite_path)

def can_evolve(sprite_path: str) -> bool:
    """Check if a Pokemon with this sprite can evolve."""
    return EVOLUTION_CHAINS.get(sprite_path) is not None

