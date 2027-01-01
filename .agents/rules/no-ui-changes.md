---
trigger: always_on
description: Strictly forbid any AI model or assistant from changing UI designs or visual artwork without explicit developer instruction.
---

# Strictly No Unrequested UI or Visual Changes

No AI model or assistant working in this repository may change any UI design or visual artwork on its own while working on other tasks. Only the developer may authorize a UI or visual change by explicitly prompting or instructing the AI to make that specific change.

This strictly covers everything visible in the game:
- Birds and pigs (`assets/images/characters.png`, `game/ui/cast.py`)
- The hut and level structures
- All blocks and surfaces (wood, stone, ice, glass, metal, caps)
- The slingshot
- The main menu poster (`game/ui/poster.py`)
- The meadow scenery (`game/ui/assets.py`)
- The HUD, buttons, panels, fonts, colors, and layouts (`game/ui/hud.py`, `game/ui/menus.py`, `game/ui/scenes.py`)

Do not edit, redraw, recolour, restyle, reposition, or replace any visual element along the way while implementing other features, Milestone 7, or to satisfy another rule (including Rule 3 in `docs/ARCHITECTURE.md`). If a task seems to require a visual change, stop and ask the developer first.
