PIXEL RACING — Python / Pygame

1. Extract the entire ZIP into a folder.
2. Install Python 3.10 or newer from python.org if needed.
3. Open this folder in VS Code and open its terminal.
4. Run: python -m pip install -r requirements.txt
5. Run: python main.py
On Windows you can use py instead of python.

WASD / arrow keys to drive; ESC pauses. Mouse mode is in Settings.
main.py handles rendering, sound, menus and saving. engine.py handles race simulation.
assets/ contains individual supplied sprite crops. save.json is created locally.
The cone reference was watermarked; replace it with a licensed clean asset before publishing.
The game uses original synthesized arcade tones. No web browser is needed.

TEN LEVELS: Complete each track to unlock the next. The five new tracks
are Coastal Rush, Canyon Chase, Midnight Run, Volcano Sprint and
Champion Circuit. Existing save.json progress is preserved.

SHIELD: Lasts 4 seconds or absorbs 3 separate physical obstacle hits,
whichever comes first. The third hit is protected before the shield breaks.
Collecting another shield refreshes both limits. Oil still causes slippery
steering and does not consume a shield charge.
