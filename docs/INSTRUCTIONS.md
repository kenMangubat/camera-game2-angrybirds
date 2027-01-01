# Fingerfling: game instructions

This is the design for the first version. Details may change as the game is built and tested.

## What the game is about

The Clunkers, a gang of grumpy scrap robots, have built towers out of stolen junk. You command a team of comet critters. Fling them from a slingshot, bring the towers down and knock out every Clunker.

## Goal

- **Win:** knock out every Clunker in the level.
- **Lose:** run out of critters while a Clunker is still standing.
- **Stars:** earn up to three. The more critters you have left, the more stars you get.

## Controls

Sit where the webcam can see your whole hand. A dot on the screen follows your index fingertip.

| Action | What to do |
| --- | --- |
| Move the pointer | Point with your index finger |
| Switch between live video and the meadow | Press B while using hand tracking |
| Grab the critter | Hold the dot on it for half a second |
| Pull and aim | Move your finger away from the slingshot; farther means more power |
| Launch | Curl your index finger |
| Use an ability | While the critter is flying with a green ring, straighten your finger and curl it again |
| Press a button | Hold the dot on it for one second |
| Minimize the game | Hold the dot on the button with a line, or press F10 |
| Leave or return to full screen | Press F11 |

If the camera loses your hand while you are pulling, the shot is cancelled and the critter goes back to the slingshot.

## Critters

| Critter | Look | Ability |
| --- | --- | --- |
| Ember | Orange, with a flickering tail | None; a good all-rounder |
| Dash | Slim and teal, with a long streak | Bursts forward |
| Trio | Three purple sparks joined together | Splits into three |
| Boulder | Large, grey and cratered | Drops straight down; heavy |
| Nova | Glowing white and gold | Releases a shockwave |

## Blocks

| Block | Strength | Best critter |
| --- | --- | --- |
| Glass | Weak | Trio |
| Wood | Medium | Dash |
| Metal | Strong | Boulder or Nova |

## Levels

| # | Name | Structure | Critters |
| --- | --- | --- | --- |
| 1 | First Fling | One small wooden hut | 3 Ember |
| 2 | Twin Stacks | Two towers joined by a plank | 3 Ember, 1 Dash |
| 3 | Greenhouse | Wide glass rooms in a row | 2 Ember, 1 Trio |
| 4 | Seesaw Yard | A balanced beam with a robot on each end | 2 Dash, 1 Ember |
| 5 | The Well | Robots at the bottom of an open shaft | 2 Boulder, 1 Ember |
| 6 | Domino Lane | Tall slabs that topple in sequence | 2 Dash, 1 Trio |
| 7 | Hanging Crates | Crates hung by ropes from a frame | 2 Trio, 1 Dash |
| 8 | Scrap Bridge | A long bridge on thin supports | 1 Boulder, 2 Dash |
| 9 | The Vault | A metal shell around a glass core | 1 Nova, 2 Boulder |
| 10 | Clunker HQ | A three-part fortress with a boss robot | One of each |

## Final app

The finished game will be a Windows app that opens with a double-click, without installing Python. It will be saved in `D:\App\Fingerfling`.

- It should look and play the same on other computers as on the one where it was made.
- Its icon should be visible in the folder and on the taskbar.

The build steps and device checks are in sections 13 and 14 of the [architecture guide](ARCHITECTURE.md).
