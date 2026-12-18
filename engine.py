
"""
PIXEL RACING - GAME ENGINE

This file controls the main racing mechanics of Pixel Racing.
It handles the tracks, player movement, NPC traffic, obstacles,
coins, power-ups, collisions, lives, timers and scoring.

The engine is independent of the graphics and menus.
This means it controls how the game works without drawing
anything on the screen.
"""

# Import math for mathematical calculations, including sine waves.
# Import random to generate random positions, objects and NPC speeds.
import math
import random

# Import dataclass to make it easier to create classes that store data.
from dataclasses import dataclass


# ============================================================
# 1. TRACK CLASS
# ============================================================

# The Track class stores the information needed for each race track.
# frozen=True prevents track information from accidentally being changed
# while the game is running.

@dataclass(frozen=True)
class Track:
    name: str       # The name displayed when the player selects a track.
    length: int     # The total length of the track.
    time: int       # The countdown time available to complete the race.
    road: int       # The width of the racing road.
    curve: int      # Originally used to control road curves.
    ground: str     # The colour of the ground surrounding the road.
    edge: str       # The colour used for track edges.


# This list contains all ten available race tracks.
# Each track has different lengths, time limits, widths and colours.
# This allows the game to have different environments and difficulties.

TRACKS = [
    Track('Sunset Circuit', 3400, 44, 400, 35, '#697c3e', '#4e6133'),
    Track('Desert Dash', 4300, 52, 390, 65, '#bd945a', '#a67743'),
    Track('Forest Run', 5100, 60, 380, 88, '#315c48', '#234334'),
    Track('Neon Express', 5900, 67, 370, 100, '#242a4c', '#171e37'),
    Track('Alpine Final', 6800, 76, 360, 115, '#a3b9c4', '#7a939f'),
    # Levels 6–10: longer tracks, narrower roads and tighter time limits.
    Track('Coastal Rush', 7600, 82, 350, 125, '#397c92', '#2c6279'),
    Track('Canyon Chase', 8400, 88, 340, 135, '#a95d42', '#824531'),
    Track('Midnight Run', 9200, 94, 336, 145, '#303054', '#202039'),
    Track('Volcano Sprint', 10000, 100, 328, 155, '#633833', '#472723'),
    Track('Champion Circuit', 11000, 106, 320, 165, '#73633c', '#504629')
]


# ============================================================
# 2. GAME WINDOW AND POWER-UP SETTINGS
# ============================================================

# These variables define the dimensions of the game window.
# W = window width, H = window height.
# PY = the vertical position of the player's car on the screen.

W, H, PY = 800, 540, 405


# This dictionary stores how long each power-up lasts.
# The values are measured in seconds.
# Boost lasts 3 seconds, shield lasts 4 seconds, and double points lasts 10 seconds.

POWERS = {
    'boost': 3,
    'shield': 4,
    'double': 10
}

# A shield can absorb three separate obstacle collisions before breaking.
SHIELD_MAX_HITS = 3


# ============================================================
# 3. CLAMP FUNCTION
# ============================================================

# This function keeps a number within a specified minimum and maximum.
# It prevents values from going outside the allowed range.
#
# For example:
# clamp(200, 0, 170) returns 170.
# clamp(-10, 0, 170) returns 0.
#
# It is used for controlling player speed and steering.

def clamp(v, a, b):
    return max(a, min(b, v))


# ============================================================
# 4. ROAD POSITION
# ============================================================

# This function calculates the horizontal centre of the road.
# The road is kept straight and centred on the screen.
#
# W / 2 places the road in the middle of the game window.
# The z and l parameters are retained so other parts of the
# game can use the same function for different track positions.

def center(z, l):
    return W / 2


# ============================================================
# 5. OBJECT CLASS
# ============================================================

# This class stores information about objects that appear on the track.
# Objects include NPC cars, coins, obstacles and power-ups.
#
# Each object has its own position and type.
#
# z = the object's distance along the track.
# off = its horizontal offset from the centre of the road.
# kind = identifies what type of object it is.
# skin = determines which NPC car appearance is used.
# speed = controls how quickly an NPC car moves.
# done = records whether an object has already been collected
#        or interacted with.

@dataclass
class Object:
    z: float
    off: float
    kind: str
    skin: int = 0
    speed: float = 0
    done: bool = False


# ============================================================
# 6. MAIN RACE CLASS
# ============================================================

# The Race class controls an individual race.
# It manages the player's progress, traffic, objects, scoring,
# collisions, power-ups and the race's final result.

class Race:

    # --------------------------------------------------------
    # 6.1 INITIALISE A NEW RACE
    # --------------------------------------------------------

    # This function runs when a new race is started.
    #
    # index selects which track is being played.
    # car_count determines the number of available car skins.
    # seed can be used to generate repeatable random objects
    # when testing the game.

    def __init__(self, index, car_count=94, seed=None):

        # Store the selected track and its index.
        self.index = index
        self.track = l = TRACKS[index]

        # Set the player's starting position.
        # z represents forward progress along the track.
        # x represents the horizontal position of the player's car.

        self.z = 0
        self.x = center(0, l)

        # The player starts stationary.
        self.speed = 0

        # Set the countdown timer using the selected track's time limit.
        self.time = l.time

        # Give the player three lives at the beginning of the race.
        self.lives = 3

        # Initialise the player's coins and score.
        self.coins = 0
        self.score = 0

        # inv stores the remaining collision protection time.
        # slip stores how long the slippery steering effect lasts.

        self.inv = 0
        self.slip = 0

        # Store the current steering value.
        # This helps make steering movement smoother.

        self.steer = 0

        # Track how long the race has been running.
        self.elapsed = 0

        # result stores the outcome of the race.
        # None means the race is still in progress.

        self.result = None

        # Create a timer for each power-up.
        # All power-ups initially have zero remaining time.

        self.powers = dict.fromkeys(POWERS, 0.0)

        # No shield charges are available until a shield is collected.
        self.shield_hits_left = 0

        # Create an empty list that will contain all track objects.
        self.objects = []


        # ----------------------------------------------------
        # 6.2 GENERATE RANDOM TRACK OBJECTS
        # ----------------------------------------------------

        # Create a random number generator.
        # Using a seed allows the same object arrangement
        # to be generated again during testing.

        rng = random.Random(seed)

        # The first object starts 260 units along the track.
        z = 260

        # n counts how many objects have been generated.
        n = 0

        # Continue generating objects until the end of the track
        # is reached. The final 170 units are left clear.

        while z < l.length - 170:

            # Give each object a random horizontal position.
            # This spreads objects across different parts of the road.

            off = (rng.randrange(4) - 1.5) * l.road / 4

            # Select an object type using a repeating sequence.
            # This creates a mixture of traffic and obstacles,
            # as well as opportunities to collect coins.

            kind = [
                'traffic', 'cone', 'coin', 'coin',
                'traffic', 'oil', 'barrier', 'rock'
            ][n % 8]

            # Every ninth object can be replaced with a power-up.
            # The selected power-up rotates between boost,
            # shield and double points.

            if n % 9 == 1:
                kind = list(POWERS)[(n // 9) % 3]

            # Create the object and add it to the track.
            #
            # NPC cars receive a random car skin and speed.
            # Other objects do not need their own movement speed.

            self.objects.append(Object(
                z,
                off,
                kind,
                rng.randrange(car_count),
                rng.uniform(30, 65) if kind == 'traffic' else 0
            ))

            # When a coin is generated, create three additional
            # coins behind it to form a line of collectible coins.

            if kind == 'coin':
                self.objects.extend(
                    Object(z + j * 30, off, kind)
                    for j in range(1, 4)
                )

            # Increase the distance before generating the next object.
            # The random spacing helps make each track arrangement
            # slightly different.

            # Preserve the first five tracks' spacing. Later tracks
            # get denser more gradually so hazards remain avoidable.
            difficulty = min(index, 4) * 8 + max(0, index - 4) * 4
            z += rng.uniform(105 - difficulty, 145 - difficulty)

            # Move on to the next object number.
            n += 1


    # ========================================================
    # 7. MAIN GAME UPDATE FUNCTION
    # ========================================================

    # This function updates the game continuously while a race
    # is running.
    #
    # dt represents the time passed since the previous update.
    # accelerate checks whether the player is accelerating.
    # brake checks whether the player is braking.
    # steer determines the direction of steering:
    # -1 = left, 0 = straight, 1 = right.
    #
    # The function returns a list of events for the main game
    # to process, such as collecting coins or losing lives.

    def step(self, dt, accelerate=False, brake=False, steer=0):

        # If the race already has a result, stop processing
        # further player actions and collisions.

        if self.result:
            return []

        # Create an empty list to store events during this update.
        events = []

        # Get the currently selected track.
        l = self.track

        # Increase the total time the player has spent racing.
        self.elapsed += dt

        # Decrease the countdown timer.
        # max() prevents the timer from becoming negative.

        self.time = max(0, self.time - dt)

        # If the timer reaches zero, the player loses the race.
        # Return the defeat event so the main game can display
        # the game-over screen.

        if self.time <= 0:
            self.result = 'defeat'
            return ['defeat']


        # ----------------------------------------------------
        # 7.1 UPDATE TEMPORARY EFFECTS
        # ----------------------------------------------------

        # Decrease the remaining collision protection time.
        self.inv = max(0, self.inv - dt)

        # Decrease the remaining slippery steering time.
        self.slip = max(0, self.slip - dt)

        # Reduce the remaining duration of every active power-up.
        # A power-up automatically expires when its timer reaches zero.

        for k in self.powers:
            self.powers[k] = max(0, self.powers[k] - dt)

        # Clear the shield charges when its timer expires. The small
        # tolerance prevents floating-point rounding from extending the shield.
        if self.powers['shield'] <= 1e-9:
            self.powers['shield'] = 0
            self.shield_hits_left = 0


        # ----------------------------------------------------
        # 7.2 PLAYER SPEED AND ACCELERATION
        # ----------------------------------------------------

        # Change the player's speed depending on their controls.
        #
        # Braking reduces speed by 220 units per second.
        # Accelerating increases speed by 100 units per second.
        # Releasing the accelerator gradually reduces speed.
        #
        # Normal maximum speed is 170.
        # When boost is active, maximum speed increases to 270.

        self.speed = clamp(
            self.speed + (-220 if brake else 100 if accelerate else -28) * dt,
            0,
            270 if self.powers['boost'] else 170
        )


        # ----------------------------------------------------
        # 7.3 PLAYER STEERING
        # ----------------------------------------------------

        # Smoothly move the steering value towards the player's
        # requested steering direction.
        #
        # Normal steering uses a smoothing multiplier of 12.
        # When driving over oil, the multiplier becomes 2,
        # making the car slower to respond to steering input.

        self.steer += (
            clamp(steer, -1, 1) - self.steer
        ) * min(1, dt * (2 if self.slip else 12))

        # Move the player's car horizontally.
        # Steering speed increases slightly as the car gets faster.
        #
        # If the oil effect is active, an additional sine calculation
        # creates a sideways sliding movement.

        self.x += self.steer * (110 + self.speed * .75) * dt + (
            math.sin(self.elapsed * 12) * 75 * dt
            if self.slip else 0
        )


        # ----------------------------------------------------
        # 7.4 UPDATE PLAYER TRACK POSITION
        # ----------------------------------------------------

        # Increase the player's distance along the track.
        # The distance travelled depends on the current speed
        # and the amount of time passed.

        self.z += self.speed * dt

        # Find the centre of the road at the player's position.
        cx = center(self.z, l)

        # Calculate the maximum distance the player can move
        # away from the centre without leaving the road.

        edge = l.road / 2 - 17

        # Prevent the player from steering outside the road.
        # The player's horizontal position is restricted
        # between the left and right road boundaries.

        self.x = clamp(
            self.x,
            cx - edge,
            cx + edge
        )


        # ====================================================
        # 8. NPC TRAFFIC AND OBJECT COLLISIONS
        # ====================================================

        # Go through every object currently placed on the track.
        # This allows the game to update NPC movement and check
        # whether the player has collided with or collected anything.

        for o in self.objects:

            # Skip objects that have already been collected
            # or have already interacted with the player.

            if o.done:
                continue

            # ------------------------------------------------
            # 8.1 NPC CAR MOVEMENT
            # ------------------------------------------------

            # Move NPC cars forward using their individual speeds.
            # Their positions are not capped at the finish line.
            # This allows them to drive across the finish line
            # instead of stopping before it.

            if o.kind == 'traffic':
                o.z += o.speed * dt


            # ------------------------------------------------
            # 8.2 DETECT COLLECTIBLE OBJECTS
            # ------------------------------------------------

            # Identify coins and power-ups as collectible objects.
            # These use a slightly smaller collision distance
            # than traffic and other obstacles.

            collectible = o.kind == 'coin' or o.kind in POWERS

            # Check whether the player is close enough to an object.
            #
            # The first condition checks the distance along the track.
            # The second condition checks the horizontal distance.
            #
            # If both conditions are satisfied, a collision or
            # collection has occurred.

            if abs(o.z - self.z) < (25 if collectible else 35) and abs(
                center(o.z, l) + o.off - self.x
            ) < (28 if collectible else 32):

                # Mark the object as completed so it cannot
                # be collected or collided with again.

                o.done = True


                # --------------------------------------------
                # 8.3 COIN COLLECTION
                # --------------------------------------------

                # If the player collects a coin, increase their
                # coin total by one.
                #
                # Each coin normally gives 10 points.
                # When double points is active, each coin
                # gives 20 points instead.

                if o.kind == 'coin':
                    self.coins += 1

                    self.score += (
                        20 if self.powers['double'] else 10
                    )

                    # Add a coin event so the main game can
                    # play a sound and update the displayed credits.

                    events.append('coin')


                # --------------------------------------------
                # 8.4 POWER-UP COLLECTION
                # --------------------------------------------

                # Check whether the collected object is a power-up.
                # If it is, activate it by setting its timer to
                # the duration stored in the POWERS dictionary.

                elif o.kind in POWERS:
                    self.powers[o.kind] = POWERS[o.kind]

                    # A new shield refreshes both the timer and all three charges.
                    if o.kind == 'shield':
                        self.shield_hits_left = SHIELD_MAX_HITS

                    # Send the power-up event to the main game
                    # so it can display the effect and play a sound.

                    events.append(o.kind)


                # --------------------------------------------
                # 8.5 OIL COLLISION
                # --------------------------------------------

                # If the player drives over oil, activate the
                # slippery steering effect for 2.5 seconds.

                elif o.kind == 'oil':
                    self.slip = 2.5

                    # Inform the main game that oil was hit.

                    events.append('oil')


                # --------------------------------------------
                # 8.6 OTHER OBSTACLE COLLISIONS
                # --------------------------------------------

                # Traffic, cones, barriers and rocks each consume one shield
                # charge. Objects are marked done above, so the same object
                # cannot consume multiple charges on consecutive frames.
                elif self.powers['shield'] > 0:
                    # Keep the existing collision slowdown, but do not lose a life.
                    self.speed *= .55
                    self.shield_hits_left -= 1
                    events.append('protected')

                    # The third hit is still protected, but immediately breaks
                    # the shield. A later collision can now cost a life.
                    if self.shield_hits_left <= 0:
                        self.shield_hits_left = 0
                        self.powers['shield'] = 0

                # Without a shield, retain the original damage cooldown.
                # Shielded hits do not start this cooldown, so distinct
                # obstacles always use a charge while the shield is active.
                elif not self.inv:
                    # Prevent consecutive unprotected hits from removing lives too quickly.
                    self.inv = 1.3
                    self.speed *= .55
                    self.lives -= 1
                    events.append('hit')

                    # End the race if the player loses their last life.
                    if self.lives <= 0:
                        self.result = 'defeat'
                        return events + ['defeat']


        # ====================================================
        # 9. FINISH LINE AND VICTORY CONDITION
        # ====================================================

        # Check whether the player has travelled far enough
        # to reach the end of the selected track.

        if self.z >= l.length:

            # Keep the player's final position at the end
            # of the track rather than allowing it to increase.

            self.z = l.length

            # Store victory as the race result.

            self.result = 'victory'

            # Send a victory event to the main game.
            # This allows it to display the victory screen,
            # play a sound and save the player's score.

            events.append('victory')

        # Return all events that occurred during this update.

        return events


    # ========================================================
    # 10. TIME BONUS CALCULATION
    # ========================================================

    # This property calculates the extra points awarded
    # when the player successfully completes a race.
    #
    # The player receives 20 bonus points for every second
    # remaining on the countdown timer.
    #
    # If the player loses, their time bonus is zero.

    @property
    def bonus(self):
        return int(self.time * 20) if self.result == 'victory' else 0


    # ========================================================
    # 11. FINAL SCORE CALCULATION
    # ========================================================

    # This property calculates the player's final score.
    #
    # It combines:
    # 1. Points collected during the race.
    # 2. The remaining-time bonus.
    # 3. A completion reward based on the track number.
    #
    # The completion reward is 500 points multiplied
    # by the track's position in the track list.
    #
    # Completion rewards are only given for a victory.

    @property
    def total(self):
        return (
            self.score
            + self.bonus
            + (500 * (self.index + 1) if self.result == 'victory' else 0)
        )
