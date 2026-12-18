"""
PIXEL RACING
Main game file.

This file controls the Pygame window, menus, graphics, sound effects,
player controls, garage, settings and saving/loading player progress.

The actual racing calculations are handled separately in engine.py.
"""

# ============================================================
# 1. IMPORTS AND INITIAL GAME SETUP
# ============================================================

import pygame as pg
import json
import math
import random
import array
from pathlib import Path

# Import the racing classes and track information from engine.py.
from engine import Race, TRACKS, W, H, PY, center, clamp, POWERS, SHIELD_MAX_HITS


# Find the folder containing this Python file.
# This allows the game to locate its assets and save file.
ROOT = Path(__file__).resolve().parent

# Location of the file used to save player progress.
SAVE = ROOT / 'save.json'


# Initialise the Pygame audio system and the main Pygame modules.
pg.mixer.pre_init(22050, -16, 1, 512)
pg.init()

# Create the game window and its frame-rate clock.
screen = pg.display.set_mode((W, H))
pg.display.set_caption('PIXEL RACING')
clock = pg.time.Clock()


# Create the fonts used throughout the game interface.
fonts = {
    n: pg.font.SysFont('consolas', n, bold=True)
    for n in (14, 18, 22, 30, 42, 64)
}


# Main colours used for the interface and text.
WHITE = '#f7f1dc'
GOLD = '#ffd052'
CYAN = '#59e8ff'
DARK = '#10192a'


# Default player information.
# This information is updated when the player buys cars,
# earns coins or changes their settings.
profile = {
    'coins': 0,
    'owned': [0],
    'selected': 0,
    'unlocked': 1,
    'best': {},
    'control': 'keyboard',
    'music': 0.3,
    'sfx': 0.5
}


# Load previously saved player information.
# If the save file does not exist or contains invalid JSON,
# the game will continue using the default profile.
try:
    profile.update(json.loads(SAVE.read_text()))
except (OSError, ValueError):
    pass

# Keep existing save progress inside the available track range.
profile['unlocked'] = int(clamp(profile['unlocked'], 1, len(TRACKS)))


# ============================================================
# 2. SAVING PLAYER PROGRESS
# ============================================================

def persist():
    """
    Save the player's progress to save.json.

    This includes coins, owned cars, selected cars,
    unlocked tracks, best scores and settings.
    """

    try:
        SAVE.write_text(json.dumps(profile, indent=2))
    except OSError:
        # Prevent a missing or inaccessible save file
        # from immediately stopping the game.
        pass


# ============================================================
# 3. LOADING AND DISPLAYING GAME ASSETS
# ============================================================

def load(name):
    """
    Load an image from the assets folder.

    If an image cannot be found or loaded, a basic
    placeholder image is created instead.
    """

    try:
        return pg.image.load(
            str(ROOT / 'assets' / f'{name}.png')
        ).convert_alpha()

    except (OSError, pg.error):
        s = pg.Surface((24, 36), pg.SRCALPHA)
        s.fill((255, 100, 40))
        return s


# Load the game objects and all 94 available car images.
assets = {
    name: load(name)
    for name in (
        ['coin', 'cone', 'boost', 'shield', 'double']
        + [f'car{i}' for i in range(94)]
    )
}


# Store resized images so they do not need to be resized
# repeatedly every time they are displayed.
scaled = {}


def sprite(name, x, y, w, h):
    """
    Display an image at a particular position and size.

    The image is resized while keeping its original proportions.
    Resized versions are cached to improve performance.
    """

    key = (name, w, h)

    if key not in scaled:
        im = assets[name]
        iw, ih = im.get_size()

        ratio = min(w / iw, h / ih)

        scaled[key] = pg.transform.scale(
            im,
            (
                max(1, round(iw * ratio)),
                max(1, round(ih * ratio))
            )
        )

    im = scaled[key]

    # Position the image using its centre.
    screen.blit(
        im,
        im.get_rect(center=(int(x), int(y)))
    )


def text(s, x, y, n=22, color=WHITE, align='center'):
    """
    Display text on the screen.

    The alignment option controls how the text is positioned.
    """

    im = fonts[n].render(str(s), False, color)
    r = im.get_rect()

    setattr(r, align, (int(x), int(y)))

    screen.blit(im, r)


def rect(color, x, y, w, h):
    """
    Draw a rectangle using the supplied colour and dimensions.
    """

    pg.draw.rect(
        screen,
        color,
        pg.Rect(int(x), int(y), int(w), int(h))
    )


def panel(x, y, w, h):
    """
    Draw a dark interface panel with a border.

    These panels are used to organise information
    such as the score, timer and menu sections.
    """

    rect('#091321', x, y, w, h)

    pg.draw.rect(
        screen,
        '#344c63',
        (x, y, w, h),
        2
    )


# Stores clickable buttons currently displayed on the screen.
buttons = []


# ============================================================
# 4. BUTTONS AND GAME STATE
# ============================================================

def button(label, x, y, w, h, action, enabled=True):
    """
    Draw a clickable button.

    The button changes appearance when the mouse moves over it.
    Its action is stored so the main event loop can activate it.
    """

    r = pg.Rect(x, y, w, h)

    hover = r.collidepoint(pg.mouse.get_pos())

    # Choose the button colour depending on whether
    # the button is enabled and whether the mouse is over it.
    rect(
        '#26475a' if hover and enabled
        else '#172b40' if enabled
        else '#20242d',
        x, y, w, h
    )

    pg.draw.rect(
        screen,
        CYAN if hover and enabled
        else '#57768a' if enabled
        else '#3c414b',
        r,
        2
    )

    text(
        label,
        r.centerx,
        r.centery,
        18,
        WHITE if enabled else '#747b88'
    )

    # Only enabled buttons can be clicked.
    if enabled:
        buttons.append((r, action))


# Variables controlling the current game state.
state = 'menu'
race = None
page = 0
particles = []
tick = 0
music_timer = 0
note = 0
running = True

# Stores generated sound effects to avoid recreating them.
sounds = {}


# ============================================================
# 5. SOUND EFFECT GENERATION
# ============================================================

def tone(freq, duration, volume):
    """
    Generate and play a simple sound effect.

    The sound is generated using a sine wave.
    Previously generated sounds are stored in a dictionary
    so they can be reused.
    """

    # Do not attempt to play sound if the mixer is unavailable
    # or the selected volume is zero.
    if not pg.mixer.get_init() or volume <= 0:
        return

    key = (freq, duration, round(volume, 2))

    if key not in sounds:

        # Generate the sound samples.
        samples = array.array(
            'h',
            (
                int(
                    2800
                    * volume
                    * (1 - i / (22050 * duration))
                    * (
                        1
                        if math.sin(
                            2 * math.pi * freq * i / 22050
                        ) > 0
                        else -1
                    )
                )
                for i in range(int(22050 * duration))
            )
        )

        sounds[key] = pg.mixer.Sound(buffer=samples)

    sounds[key].play()


# ============================================================
# 6. CHANGING GAME SCREENS AND STARTING RACES
# ============================================================

def go(s):
    """
    Change the current screen or game state.

    Examples include the main menu, garage, settings and pause screen.
    """

    global state
    state = s


def start(i):
    """
    Start a race using the selected track.

    A new Race object is created and old particles are cleared.
    """

    global race, state, particles

    # Do not start locked or out-of-range tracks.
    if not 0 <= i < min(profile['unlocked'], len(TRACKS)):
        return

    race = Race(i)
    state = 'race'
    particles = []


def garage():
    """
    Open the garage and reset the car selection page.
    """

    global page

    page = 0
    go('garage')


def change_page(delta):
    """
    Move between pages in the garage.

    The page number is restricted so it cannot go below
    zero or beyond the final page.
    """

    global page

    page = int(clamp(page + delta, 0, 7))


def price(i):
    """
    Calculate the shop price of a car.

    More expensive cars have a higher index.
    """

    return 20 + i * 3


# ============================================================
# 7. GARAGE PURCHASES AND SETTINGS
# ============================================================

def buy(i):
    """
    Purchase or select a car.

    If the player does not already own the car,
    they must have enough coins to purchase it.
    """

    if i not in profile['owned']:

        if profile['coins'] < price(i):
            return

        profile['coins'] -= price(i)
        profile['owned'].append(i)

    # Select the car and save the updated profile.
    profile['selected'] = i
    persist()


def setting(k, v):
    """
    Change a game setting and save the updated value.

    This is used for controls, music volume and sound effects.
    """

    profile[k] = v
    persist()


# ============================================================
# 8. RACE TRACK GRAPHICS
# ============================================================

def draw_road(l, z):
    """
    Draw the racing track and surrounding scenery.

    The road position changes depending on the player's
    progress, creating the appearance of movement.
    """

    screen.fill(l.ground)

    # Draw the road in horizontal strips.
    for y in range(0, H, 6):

        world = z + PY - y

        cx = center(world, l)
        left = cx - l.road / 2
        right = cx + l.road / 2

        # Draw alternating road-edge sections.
        if int(world // 95) % 2:
            rect(l.edge, 0, y, W, 6)

        # Draw the main road surface.
        rect('#242b35', left, y, l.road, 6)

        # Draw alternating kerb colours.
        curb = (
            '#f5e4bd'
            if int(world // 24) % 2
            else '#e65449'
        )

        rect(curb, left - 8, y, 8, 6)
        rect(curb, right, y, 8, 6)

        # Draw the road lane markings.
        for lane in (1, 2, 3):

            if int(world // 40) % 2:
                rect(
                    '#94969b',
                    left + l.road * lane / 4 - 2,
                    y,
                    4,
                    6
                )

    # Draw scenery alongside the road.
    for j in range(
        int((z - 150) // 95),
        int((z + PY + 95) // 95) + 1
    ):

        world = j * 95
        y = PY + z - world
        cx = center(world, l)

        for side in (-1, 1):

            x = cx + side * (
                l.road / 2 + 32 + (j % 3) * 19
            )

            # Scenery for the second track.
            if l == TRACKS[1]:

                rect('#704b31', x - 5, y - 10, 10, 22)
                rect('#49704b', x - 8, y - 17, 16, 17)

            # Scenery for the fourth track.
            elif l == TRACKS[3]:

                rect('#12223a', x - 12, y - 20, 24, 39)

                rect(
                    '#64dfff' if j % 2 else '#f04bc7',
                    x - 9,
                    y - 15,
                    18,
                    4
                )

            # New tracks use their own roadside details and colours.
            elif l in TRACKS[5:]:
                if l == TRACKS[5]:  # Coastal rocks and beach markers.
                    rect('#dccda5', x - 13, y - 8, 26, 14)
                    rect('#eef2dc', x - 3, y - 24, 6, 24)
                elif l == TRACKS[6]:  # Canyon rock formations.
                    rect('#6e3528', x - 14, y - 15, 28, 28)
                    rect('#d48b59', x - 8, y - 20, 16, 22)
                elif l == TRACKS[7]:  # Midnight street lights.
                    rect('#131827', x - 3, y - 24, 6, 34)
                    rect('#b9aaff', x - 10, y - 25, 20, 5)
                elif l == TRACKS[8]:  # Volcanic rocks and glowing seams.
                    rect('#271e22', x - 13, y - 15, 26, 25)
                    rect('#fa7543', x - 4, y - 12, 8, 18)
                else:  # Champion Circuit gold trackside banners.
                    rect('#28252a', x - 3, y - 23, 6, 34)
                    rect('#ffd052', x - 12, y - 23, 24, 12)

            # Default scenery for the original remaining tracks.
            else:

                rect('#53412d', x - 4, y, 8, 13)
                rect('#203c30', x - 13, y - 17, 26, 22)

                rect(
                    '#49784c' if l != TRACKS[4] else '#dce8ef',
                    x - 9,
                    y - 20,
                    18,
                    20
                )

    # Calculate the screen position of the finish line.
    fy = PY + z - l.length

    if -35 < fy < H:

        left = center(l.length, l) - l.road / 2

        # Create the chequered finish line.
        for row in range(3):

            for x in range(0, l.road, 16):

                rect(
                    WHITE if (x // 16 + row) % 2
                    else '#111722',
                    left + x,
                    fy + row * 12,
                    min(16, l.road - x),
                    12
                )

        text(
            'FINISH',
            center(l.length, l),
            fy - 20,
            22,
            GOLD
        )


# ============================================================
# 9. DRAWING THE RACE AND GAMEPLAY INTERFACE
# ============================================================

def draw_race():
    """
    Display the active race.

    This includes the track, obstacles, coins, power-ups,
    player car, timer, score, lives and speed.
    """

    r = race
    l = r.track

    # Draw the road and scenery first.
    draw_road(l, r.z)

    # Display objects positioned along the track.
    for o in r.objects:

        if o.done:
            continue

        y = PY + r.z - o.z
        x = center(o.z, l) + o.off

        # Do not draw objects outside the visible area.
        if not -65 < y < H + 65:
            continue

        # Display traffic cars.
        if o.kind == 'traffic':

            sprite(f'car{o.skin}', x, y, 40, 66)

        # Display coins and power-ups.
        elif o.kind in assets:

            sprite(
                o.kind,
                x,
                y,
                29 if o.kind == 'coin' else 37,
                37
            )

        # Draw oil patches.
        elif o.kind == 'oil':

            pg.draw.ellipse(
                screen,
                '#11151e',
                (x - 23, y - 12, 46, 24)
            )

            pg.draw.ellipse(
                screen,
                '#56516b',
                (x - 12, y - 7, 16, 6)
            )

        # Draw barriers.
        elif o.kind == 'barrier':

            rect('#e9e4d5', x - 26, y - 10, 52, 20)

            for j in range(4):
                rect(
                    '#e96631',
                    x - 25 + j * 13,
                    y - 9,
                    7,
                    18
                )

        # Draw rocks.
        elif o.kind == 'rock':

            pg.draw.polygon(
                screen,
                '#848b96',
                [
                    (x - 20, y + 10),
                    (x - 15, y - 12),
                    (x + 6, y - 17),
                    (x + 20, y),
                    (x + 14, y + 12)
                ]
            )

            rect('#b5bcc0', x - 10, y - 9, 16, 7)

    # Display the visual effect when the boost is active.
    if r.powers['boost']:

        for j in range(4):

            rect(
                GOLD if j % 2 else '#ff733b',
                r.x - 8 + j * 5,
                PY + 29,
                3,
                12 + int(tick * 30 + j * 3) % 14
            )

    # Display the player's car.
    # The car remains fully visible while the shield is active.
    # Without a shield, the normal temporary blinking effect remains.
    if (
        r.powers['shield']
        or not r.inv
        or int(r.inv * 12) % 2 == 0
    ):

        sprite(
            f"car{profile['selected']}",
            r.x,
            PY,
            43,
            70
        )

    # Draw the shield outline around the player.
    if r.powers['shield']:

        pg.draw.ellipse(
            screen,
            CYAN,
            (r.x - 30, PY - 43, 60, 86),
            3
        )

    # Display particles created by collisions and collected objects.
    for p in particles:
        rect(p[4], p[0], p[1], 4, 4)

    # Display the remaining race time.
    panel(12, 12, 170, 88)

    text('TIME LEFT', 24, 20, 14, CYAN, 'topleft')

    text(
        f'{r.time:05.1f}',
        97,
        64,
        42,
        GOLD if r.time > 10 else '#ff6565'
    )

    # Display the current level, coins and score.
    panel(595, 12, 193, 105)

    text(
        f'LEVEL {r.index + 1:02}',
        607, 21, 18, CYAN, 'topleft'
    )

    text(
        f'COINS  {r.coins:03}',
        607, 49, 18, GOLD, 'topleft'
    )

    text(
        f'SCORE  {r.score:05}',
        607, 77, 18, WHITE, 'topleft'
    )

    # Display the player's remaining lives.
    panel(12, 110, 170, 66)

    text('LIVES', 23, 118, 14, WHITE, 'topleft')

    for i in range(3):

        if i < r.lives:

            sprite(
                f"car{profile['selected']}",
                44 + i * 43,
                151,
                22,
                33
            )

        else:

            text(
                'X',
                44 + i * 43,
                151,
                22,
                '#ed6666'
            )

    # Display the player's current speed.
    panel(12, 185, 170, 55)

    text(
        f'{int(r.speed * 1.8):03} KM/H',
        97,
        212,
        22,
        CYAN
    )

    # Display active power-ups and their remaining durations.
    for i, (k, v) in enumerate(
        (kv for kv in r.powers.items() if kv[1] > 0)
    ):

        panel(650, 130 + i * 48, 138, 42)

        sprite(k, 672, 151 + i * 48, 26, 28)

        # The shield displays both its remaining time and obstacle charges.
        if k == 'shield':
            text(f'{v:.1f}s', 733, 143 + i * 48, 14, GOLD)
            text(f'{r.shield_hits_left} hits left', 733, 160 + i * 48, 14, CYAN)
        else:
            text(f'{v:.1f}s', 733, 151 + i * 48, 18, GOLD)


    # Draw the progress bar showing race completion.
    rect('#142032', 240, 18, 320, 12)

    rect(
        CYAN,
        240,
        18,
        320 * r.z / l.length,
        12
    )

    text(l.name, 400, 46, 18, WHITE)

    # Add the pause button.
    button(
        'PAUSE',
        680,
        490,
        108,
        36,
        lambda: go('pause')
    )


# ============================================================
# 10. BACKGROUND AND MENU DISPLAY FUNCTIONS
# ============================================================

def backdrop():
    """
    Draw the animated background used by the menus.

    The background includes a moving road and several cars.
    A dark overlay makes menu text easier to read.
    """

    draw_road(TRACKS[0], tick * 85)

    shade = pg.Surface((W, H), pg.SRCALPHA)
    shade.fill((4, 10, 21, 205))

    screen.blit(shade, (0, 0))

    # Display moving background cars.
    for i in range(4):

        sprite(
            f'car{i}',
            220 + i * 118,
            (tick * (60 + i * 13) + i * 130) % 650 - 55,
            33,
            54
        )

    # Add another overlay to darken the background.
    shade.fill((4, 10, 21, 100))
    screen.blit(shade, (0, 0))


def heading(title, sub=''):
    """
    Display a heading and subtitle on menu screens.
    """

    text(title, 400, 56, 42, GOLD)
    text(sub, 400, 98, 18, CYAN)


def back():
    """
    Display a button that returns the player to the main menu.
    """

    button(
        'MAIN MENU',
        20,
        490,
        155,
        36,
        lambda: go('menu')
    )


# ============================================================
# 11. MAIN MENU
# ============================================================

def draw_menu():
    """
    Display the main menu.

    Players can start a game, select a track,
    visit the garage, view instructions, change settings
    or quit the game.
    """

    backdrop()

    panel(190, 25, 420, 490)

    text('INSERT COIN • ARCADE', 400, 57, 14, CYAN)
    text('PIXEL', 400, 112, 64, GOLD)
    text('RACING', 400, 173, 64, WHITE)

    # Each menu button has its own action.
    menu_buttons = [
        ('START GAME', lambda: start(profile['unlocked'] - 1)),
        ('LEVEL SELECTION', lambda: go('levels')),
        ('GARAGE / SHOP', garage),
        ('INSTRUCTIONS', lambda: go('help')),
        ('SETTINGS', lambda: go('settings')),
        ('QUIT', quit_game)
    ]

    for i, (label, action) in enumerate(menu_buttons):

        button(
            label,
            255,
            216 + i * 43,
            290,
            37,
            action
        )

    # Show the player's coins and unlocked tracks.
    text(
        f"CREDITS {profile['coins']}   •   TRACKS {profile['unlocked']}/{len(TRACKS)}",
        400,
        492,
        14,
        GOLD
    )


def quit_game():
    """
    Stop the main game loop when the player selects Quit.
    """

    global running
    running = False


# ============================================================
# 12. TRACK SELECTION, GARAGE, HELP AND SETTINGS MENUS
# ============================================================

def draw_other():
    """
    Display the menu screen selected by the current game state.

    This function handles the track selection screen,
    garage, instructions and settings.
    """

    backdrop()

    # --------------------------------------------------------
    # TRACK SELECTION
    # --------------------------------------------------------

    if state == 'levels':

        heading(
            'SELECT TRACK',
            'Beat the clock to unlock the next circuit'
        )

        for i, l in enumerate(TRACKS):

            unlocked = i < profile['unlocked']
            best = profile['best'].get(str(i))

            # Show the best score, readiness or locked status.
            label = (
                f'{i + 1:02}  {l.name}  |  '
                f'{str(best) + " pts" if best is not None else "READY" if unlocked else "LOCKED"}'
            )

            # Two columns of five keep all ten tracks visible.
            button(
                label,
                22 + (i // 5) * 382,
                125 + (i % 5) * 67,
                372,
                55,
                lambda i=i: start(i),
                unlocked
            )

        back()

    # --------------------------------------------------------
    # GARAGE AND CAR SHOP
    # --------------------------------------------------------

    elif state == 'garage':

        heading(
            'GARAGE',
            f"CREDITS: {profile['coins']}   |   PAGE {page + 1}/8"
        )

        # Display up to 12 cars on each garage page.
        for j, i in enumerate(
            range(page * 12, min(94, page * 12 + 12))
        ):

            x = 26 + (j % 6) * 125
            y = 122 + (j // 6) * 170

            panel(x, y, 116, 155)

            sprite(
                f'car{i}',
                x + 58,
                y + 46,
                51,
                77
            )

            text(
                f'CAR {i + 1:02}',
                x + 58,
                y + 92,
                14,
                CYAN
            )

            # Check whether the car is owned or selected.
            owned = i in profile['owned']
            selected = i == profile['selected']

            # Display the correct shop button.
            label = (
                'SELECTED'
                if selected
                else 'SELECT'
                if owned
                else f'{price(i)} C'
            )

            button(
                label,
                x + 6,
                y + 111,
                104,
                32,
                lambda i=i: buy(i),
                not selected and (
                    owned or profile['coins'] >= price(i)
                )
            )

        # Allow the player to move between garage pages.
        button(
            'PREV',
            270,
            472,
            110,
            40,
            lambda: change_page(-1),
            page > 0
        )

        button(
            'NEXT',
            420,
            472,
            110,
            40,
            lambda: change_page(1),
            page < 7
        )

        back()

    # --------------------------------------------------------
    # INSTRUCTIONS SCREEN
    # --------------------------------------------------------

    elif state == 'help':

        heading(
            'HOW TO PLAY',
            'Reach the chequered finish before time runs out'
        )

        lines = [
            'W / UP: accelerate     S / DOWN: brake',
            'A / LEFT: steer        D / RIGHT: steer',
            'Mouse mode: move to steer, hold left to accelerate',
            'Hold right mouse button to brake. ESC pauses.',
            'Three lives per race. Avoid traffic, cones and rocks.',
            'Coins: 10 points each + 1 shop credit.',
            f'Boost: {POWERS["boost"]}s   Double points: {POWERS["double"]}s',
            f'Shield: lasts {POWERS["shield"]}s or until {SHIELD_MAX_HITS} obstacle hits.',
            'The third hit is protected, then the shield breaks.',
            'Oil still makes steering slippery and uses no shield charge.',
            'Finish fast for bonus points.'
        ]

        for i, line in enumerate(lines):

            text(
                line,
                400,
                125 + i * 33,
                18
            )

        back()

    # --------------------------------------------------------
    # SETTINGS SCREEN
    # --------------------------------------------------------

    elif state == 'settings':

        heading(
            'SETTINGS',
            'Choose one control method'
        )

        # Allow the player to choose keyboard or mouse controls.
        button(
            'KEYBOARD' + (
                ' *' if profile['control'] == 'keyboard' else ''
            ),
            170,
            140,
            220,
            55,
            lambda: setting('control', 'keyboard')
        )

        button(
            'MOUSE' + (
                ' *' if profile['control'] == 'mouse' else ''
            ),
            410,
            140,
            220,
            55,
            lambda: setting('control', 'mouse')
        )

        # Allow the player to adjust music and sound effects.
        for i, k in enumerate(('music', 'sfx')):

            y = 245 + i * 95

            text(
                f'{k.upper()}  {round(profile[k] * 100)}%',
                400,
                y,
                22
            )

            # Reduce the selected volume.
            button(
                '-',
                230,
                y + 20,
                80,
                40,
                lambda k=k: setting(
                    k,
                    round(max(0, profile[k] - 0.1), 1)
                )
            )

            # Increase the selected volume.
            button(
                '+',
                490,
                y + 20,
                80,
                40,
                lambda k=k: setting(
                    k,
                    round(min(1, profile[k] + 0.1), 1)
                )
            )

            # Display the volume bar.
            rect('#23364a', 325, y + 35, 150, 10)

            rect(
                CYAN,
                325,
                y + 35,
                150 * profile[k],
                10
            )

        back()


# ============================================================
# 13. PAUSE SCREEN AND RACE RESULTS
# ============================================================

def draw_result():
    """
    Display the pause screen or the final race results.

    The result screen shows the player's score, time,
    collected coins and time bonus.
    """

    draw_race()

    # Remove the normal gameplay buttons before drawing
    # the buttons for the result or pause screen.
    buttons.clear()

    shade = pg.Surface((W, H), pg.SRCALPHA)
    shade.fill((0, 0, 0, 180))

    screen.blit(shade, (0, 0))

    panel(175, 55, 450, 430)

    # --------------------------------------------------------
    # PAUSE MENU
    # --------------------------------------------------------

    if state == 'pause':

        text('PAUSED', 400, 125, 42, GOLD)

        button(
            'RESUME',
            265,
            185,
            270,
            55,
            lambda: go('race')
        )

        button(
            'RESTART',
            265,
            255,
            270,
            55,
            lambda: start(race.index)
        )

        button(
            'MAIN MENU',
            265,
            325,
            270,
            55,
            lambda: go('menu')
        )

        return

    # --------------------------------------------------------
    # VICTORY OR GAME OVER
    # --------------------------------------------------------

    win = state == 'victory'

    text(
        'ALL TRACKS COMPLETE!'
        if win and race.index == len(TRACKS) - 1
        else 'VICTORY!' if win else 'GAME OVER',
        400,
        108,
        30 if win and race.index == len(TRACKS) - 1 else 42,
        GOLD if win else '#ff7777'
    )

    text(
        race.track.name,
        400,
        150,
        18,
        CYAN
    )

    # Display the final race statistics.
    results = [
        ('FINAL SCORE', race.total),
        ('TIME', f'{race.elapsed:.1f}s'),
        ('COINS', race.coins),
        ('TIME BONUS', race.bonus)
    ]

    for i, (label, value) in enumerate(results):

        text(
            label,
            220,
            196 + i * 39,
            18,
            WHITE,
            'midleft'
        )

        text(
            value,
            580,
            196 + i * 39,
            22,
            GOLD,
            'midright'
        )

    # Select the correct next action depending on the result.
    button(
        'CONTINUE'
        if win and race.index < len(TRACKS) - 1
        else 'LEVEL SELECT'
        if win
        else 'RETRY',
        225,
        370,
        350,
        44,
        lambda: (
            start(race.index + 1)
            if win and race.index < len(TRACKS) - 1
            else go('levels')
            if win
            else start(race.index)
        )
    )

    button(
        'MAIN MENU',
        225,
        425,
        350,
        40,
        lambda: go('menu')
    )


# ============================================================
# 14. GAME UPDATE AND PLAYER CONTROLS
# ============================================================

def update(dt):
    """
    Update the game logic.

    This function handles music, player input, race events,
    particle movement and the transition to result screens.
    """

    global state, music_timer, note

    # --------------------------------------------------------
    # BACKGROUND MUSIC
    # --------------------------------------------------------

    if state != 'pause':

        music_timer -= dt

        if music_timer <= 0:

            melody = [
                262, 330, 392, 523, 392, 330,
                294, 349, 440, 587, 440, 349
            ]

            tone(
                melody[note % len(melody)],
                0.13,
                profile['music'] * 0.30
            )

            note += 1
            music_timer = 0.24

    # Only update racing controls while a race is active.
    if state != 'race':
        return

    # --------------------------------------------------------
    # KEYBOARD AND MOUSE CONTROLS
    # --------------------------------------------------------

    keys = pg.key.get_pressed()

    if profile['control'] == 'keyboard':

        # Acceleration and braking.
        a = keys[pg.K_w] or keys[pg.K_UP]
        b = keys[pg.K_s] or keys[pg.K_DOWN]

        # Calculate steering direction.
        steer = (
            int(keys[pg.K_d] or keys[pg.K_RIGHT])
            - int(keys[pg.K_a] or keys[pg.K_LEFT])
        )

    else:

        # Mouse controls allow the player to steer
        # by moving the mouse horizontally.
        mouse = pg.mouse.get_pressed()

        a = mouse[0]
        b = mouse[2]

        steer = clamp(
            (pg.mouse.get_pos()[0] - race.x) / 45,
            -1,
            1
        )

    # --------------------------------------------------------
    # PROCESS RACE EVENTS
    # --------------------------------------------------------

    # The Race class handles the actual movement,
    # collisions, scoring and power-up calculations.
    for event in race.step(dt, a, b, steer):

        # Add one shop coin when the player collects a coin.
        if event == 'coin':

            profile['coins'] += 1
            persist()

        # Play the correct sound effect for the event.
        tone(
            {
                'coin': 880,
                'boost': 620,
                'shield': 550,
                'double': 740,
                'hit': 110,
                'oil': 180,
                'protected': 440,
                'victory': 1046,
                'defeat': 90
            }.get(event, 440),

            0.25 if event in ('victory', 'defeat') else 0.09,

            profile['sfx']
        )

        # Create particles to provide visual feedback.
        for _ in range(12):

            particles.append([
                race.x,
                PY,
                random.uniform(-90, 90),
                random.uniform(-90, 90),
                GOLD
                if event == 'coin'
                else CYAN
                if event in ('boost', 'shield', 'double', 'protected')
                else '#ff6347',
                0.4
            ])

    # --------------------------------------------------------
    # PARTICLE MOVEMENT
    # --------------------------------------------------------

    # Move each particle according to its direction and speed.
    for p in particles:

        p[0] += p[2] * dt
        p[1] += p[3] * dt

        # Reduce the remaining particle lifetime.
        p[5] -= dt

    # Remove particles that have reached the end of their lifetime.
    particles[:] = [
        p for p in particles
        if p[5] > 0
    ]

    # --------------------------------------------------------
    # RACE COMPLETION
    # --------------------------------------------------------

    if race.result:

        # Change the game state to victory or defeat.
        state = race.result

        if state == 'victory':

            # Unlock the next track after a successful race.
            profile['unlocked'] = max(
                profile['unlocked'],
                min(len(TRACKS), race.index + 2)
            )

            # Save the player's best score for this track.
            key = str(race.index)

            profile['best'][key] = max(
                profile['best'].get(key, 0),
                race.total
            )

            persist()


# ============================================================
# 15. MAIN GAME LOOP
# ============================================================

def main():
    """
    Main game loop.

    This continuously:
    - Checks for player input.
    - Updates the game.
    - Draws the correct screen.
    - Refreshes the display.
    """

    global running, tick

    while running:

        # Limit the game to approximately 60 frames per second.
        # The maximum delta time prevents unusually large updates.
        dt = min(clock.tick(60) / 1000, 0.05)

        tick += dt

        # ----------------------------------------------------
        # HANDLE WINDOW AND KEYBOARD EVENTS
        # ----------------------------------------------------

        for e in pg.event.get():

            # Stop the game if the window is closed.
            if e.type == pg.QUIT:

                running = False

            # ESC pauses an active race.
            # It also allows the player to return from menus.
            elif e.type == pg.KEYDOWN and e.key == pg.K_ESCAPE:

                if state == 'race':

                    go('pause')

                elif state == 'pause':

                    go('race')

                elif state != 'menu':

                    go('menu')

            # ------------------------------------------------
            # HANDLE MOUSE BUTTON CLICKS
            # ------------------------------------------------

            elif e.type == pg.MOUSEBUTTONDOWN and e.button == 1:

                # Check buttons in reverse order so the most
                # recently drawn button is checked first.
                for r, action in reversed(buttons):

                    if r.collidepoint(e.pos):

                        tone(480, 0.05, profile['sfx'])

                        action()
                        break

        # ----------------------------------------------------
        # UPDATE AND DRAW THE CURRENT SCREEN
        # ----------------------------------------------------

        update(dt)

        # Clear the previous frame's clickable buttons.
        buttons.clear()

        # Display the correct screen based on the game state.
        if state == 'menu':

            draw_menu()

        elif state == 'race':

            draw_race()

        elif state in ('pause', 'victory', 'defeat'):

            draw_result()

        else:

            draw_other()

        # Update the display to show the completed frame.
        pg.display.flip()

    # --------------------------------------------------------
    # SAVE PROGRESS AND CLOSE PYGAME
    # --------------------------------------------------------

    persist()
    pg.quit()


# ============================================================
# 16. START THE GAME
# ============================================================

# This ensures the main game loop only starts when
# this file is run directly, rather than imported by another file.
if __name__ == '__main__':
    main()