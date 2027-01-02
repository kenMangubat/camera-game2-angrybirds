# Fingerfling: game instructions

This is the design for the first version. Details may change as the game is built and tested.

## What the game is about

The Clunkers, a gang of junk-hoarding green pigs, have built towers out of stolen scrap. Fling birds from a slingshot, bring the towers down and knock out every Clunker.

## Goal

- **Win:** knock out every Clunker in the level.
- **Lose:** run out of birds while a Clunker is still standing.
- **Stars:** earn up to three. The more birds you have left, the more stars you get.

## Controls

Sit where the webcam can see your whole hand. A dot on the screen follows your index fingertip.

| Action | What to do |
| --- | --- |
| Move the pointer | Point with your index finger |
| Switch between live video and the meadow | Press B while using hand tracking |
| Grab the bird | Hold the dot on it for half a second |
| Pull and aim | Move your finger away from the slingshot; farther means more power |
| Launch | Curl your index finger |
| Use an ability | When the green ring appears in flight, show the camera an open hand with all five fingers extended |
| Press a button | Hold the dot on it for one second |
| Minimize the game | Hold the dot on the button with a line, or press F10 |
| Leave or return to full screen | Press F11 |
| Switch camera | Press C |
| Mute or unmute sound | Press M |
| Restart the level | Press R |
| Quit the game | Press Esc |

If the camera loses your hand while you are pulling, the shot is cancelled and the bird goes back to the slingshot.

## Birds

The birds cycle through red, yellow and black in every campaign and practice level. The same color always has the same power. Show an open palm once in flight while the green ring is visible. Ground contact ends manual activation, even if the bird bounces.

| Bird | Power |
| --- | --- |
| Red | Standard impact. No midair power. |
| Yellow | Accelerates to 1.8 times its current speed. |
| Black | Explodes immediately on an open palm. Otherwise it scowls, turns red and explodes automatically three seconds after touching the ground. Pausing freezes the fuse. |

## Blocks

| Block | Strength |
| --- | --- |
| Glass | Weak |
| Wood | Medium |
| Metal | Strong |

## Levels

The level files use five physical profiles to vary bird size and weight. Color determines the power for every profile.

| # | Name | Structure | Physical profiles in shot order |
| --- | --- | --- | --- |
| 1 | First Fling | One small wooden hut | 3 Ember |
| 2 | Twin Stacks | Two towers joined by a plank | 3 Ember, 1 Dash |
| 3 | Greenhouse | Wide glass rooms in a row | 2 Ember, 1 Trio |
| 4 | Seesaw Yard | A balanced beam with a pig on each end | 2 Dash, 1 Ember |
| 5 | The Well | Pigs at the bottom of an open shaft | 2 Boulder, 1 Ember |
| 6 | Domino Lane | Tall slabs that topple in sequence | 2 Dash, 1 Trio |
| 7 | Hanging Crates | Crates hung by ropes from a frame | 1 Dash, 2 Trio |
| 8 | Scrap Bridge | A long bridge on thin supports | 1 Boulder, 2 Dash |
| 9 | The Vault | A metal shell around a glass core | 2 Boulder, 1 Nova |
| 10 | Clunker HQ | A three-part fortress with the boss pig | Ember, Dash, Trio, Boulder, Nova |

## Final app

The finished game will be a Windows app that opens with a double-click, without installing Python. It will be saved in `D:\App\Fingerfling`.

- It should look and play the same on other computers as on the one where it was made.
- Its icon should be visible in the folder and on the taskbar.

The build steps and device checks are in sections 13 and 14 of the [architecture guide](ARCHITECTURE.md).
