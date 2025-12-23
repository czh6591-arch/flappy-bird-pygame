#! /usr/bin/env python3

"""Flappy Bird, implemented using Pygame."""

import math
import os
from random import randint
from collections import deque

import pygame
from pygame.locals import *


FPS = 60
ANIMATION_SPEED = 0.18  # pixels per millisecond
WIN_WIDTH = 284 * 2     # BG image size: 284x512 px; tiled twice
WIN_HEIGHT = 512


class Bird(pygame.sprite.Sprite):
    """Represents the bird controlled by the player.

    The bird is the 'hero' of this game.  The player can make it climb
    (ascend quickly), otherwise it sinks (descends more slowly).  It must
    pass through the space in between pipes (for every pipe passed, one
    point is scored); if it crashes into a pipe, the game ends.

    Attributes:
    x: The bird's X coordinate.
    y: The bird's Y coordinate.
    velocity_y: The bird's vertical velocity (pixels per millisecond).
    gravity: The gravity acceleration (pixels per millisecond squared).
    lift: The upward force applied when the player jumps (pixels per millisecond).
    wind_phase: The phase for wind effect (for horizontal movement in windy weather).

    Constants:
    WIDTH: The width, in pixels, of the bird's image.
    HEIGHT: The height, in pixels, of the bird's image.
    """

    WIDTH = HEIGHT = 32
    DEFAULT_GRAVITY = 0.001  # Default gravity (px/ms²)
    DEFAULT_LIFT = -0.3      # Upward force when jumping (px/ms)
    MAX_SPEED = 0.5          # Maximum falling speed (px/ms)
    WIND_AMPLITUDE = 0.05    # Amplitude of horizontal wind movement (px/ms)
    WIND_SPEED = 0.002       # Speed of horizontal wind movement (radians per ms)

    def __init__(self, x, y, images):
        """Initialise a new Bird instance.

        Arguments:
        x: The bird's initial X coordinate.
        y: The bird's initial Y coordinate.
        images: A tuple containing the images used by this bird.  It
            must contain the following images, in the following order:
                0. image of the bird with its wing pointing upward
                1. image of the bird with its wing pointing downward
        """
        super(Bird, self).__init__()
        self.x, self.y = x, y
        self.velocity_y = 0.0
        self.gravity = Bird.DEFAULT_GRAVITY
        self.lift = Bird.DEFAULT_LIFT
        self.wind_phase = 0.0
        self._img_wingup, self._img_wingdown = images
        self._mask_wingup = pygame.mask.from_surface(self._img_wingup)
        self._mask_wingdown = pygame.mask.from_surface(self._img_wingdown)

    def jump(self):
        """Make the bird jump by applying upward force."""
        self.velocity_y = self.lift

    def update(self, delta_frames=1, weather='sunny'):
        """Update the bird's position based on physics and weather.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        weather: The current weather condition ('sunny', 'rainy', 'windy').
        """
        # Apply gravity
        self.velocity_y += self.gravity * frames_to_msec(delta_frames)
        # Limit maximum falling speed
        self.velocity_y = min(self.velocity_y, Bird.MAX_SPEED)
        # Update position
        self.y += self.velocity_y * frames_to_msec(delta_frames)
        
        # Apply wind effect if it's windy
        if weather == 'windy':
            self.wind_phase += Bird.WIND_SPEED * frames_to_msec(delta_frames)
            wind_offset = math.sin(self.wind_phase) * Bird.WIND_AMPLITUDE * frames_to_msec(delta_frames)
            self.x += wind_offset

    @property
    def image(self):
        """Get a Surface containing this bird's image.

        This will decide whether to return an image where the bird's
        visible wing is pointing upward or where it is pointing downward
        based on pygame.time.get_ticks().  This will animate the flapping
        bird, even though pygame doesn't support animated GIFs.
        """
        if pygame.time.get_ticks() % 500 >= 250:
            return self._img_wingup
        else:
            return self._img_wingdown

    @property
    def mask(self):
        """Get a bitmask for use in collision detection.

        The bitmask excludes all pixels in self.image with a
        transparency greater than 127."""
        if pygame.time.get_ticks() % 500 >= 250:
            return self._mask_wingup
        else:
            return self._mask_wingdown

    @property
    def rect(self):
        """Get the bird's position, width, and height, as a pygame.Rect."""
        return Rect(self.x, self.y, Bird.WIDTH, Bird.HEIGHT)


class PipePair(pygame.sprite.Sprite):
    """Represents an obstacle.

    A PipePair has a top and a bottom pipe, and only between them can
    the bird pass -- if it collides with either part, the game is over.

    Attributes:
    x: The PipePair's X position.  This is a float, to make movement
        smoother.
    y: The PipePair's Y position (for vertical movement in hard mode).
    oscillation_offset: The offset for vertical oscillation (in radians).
    image: A pygame.Surface which can be blitted to the display surface
        to display the PipePair.
    mask: A bitmask which excludes all pixels in self.image with a
        transparency greater than 127.  This can be used for collision
        detection.
    top_pieces: The number of pieces, including the end piece, in the
        top pipe.
    bottom_pieces: The number of pieces, including the end piece, in
        the bottom pipe.

    Constants:
    WIDTH: The width, in pixels, of a pipe piece.  Because a pipe is
        only one piece wide, this is also the width of a PipePair's
        image.
    PIECE_HEIGHT: The height, in pixels, of a pipe piece.
    ADD_INTERVAL: The interval, in milliseconds, in between adding new
        pipes.
    OSCILLATION_AMPLITUDE: The maximum vertical displacement (in pixels) for pipes in hard mode.
    OSCILLATION_SPEED: The speed of vertical oscillation (in radians per millisecond).
    """

    WIDTH = 80
    PIECE_HEIGHT = 32
    ADD_INTERVAL = 3000
    OSCILLATION_AMPLITUDE = 50  # Max vertical movement in hard mode
    OSCILLATION_SPEED = 0.002   # Speed of oscillation (radians per ms)

    def __init__(self, pipe_end_img, pipe_body_img):
        """Initialises a new random PipePair.

        The new PipePair will automatically be assigned an x attribute of
        float(WIN_WIDTH - 1).

        Arguments:
        pipe_end_img: The image to use to represent a pipe's end piece.
        pipe_body_img: The image to use to represent one horizontal slice
            of a pipe's body.
        """
        self.x = float(WIN_WIDTH - 1)
        self.y = 0.0
        self.oscillation_offset = randint(0, 1000) * 0.001  # Random starting offset
        self.score_counted = False

        self.image = pygame.Surface((PipePair.WIDTH, WIN_HEIGHT), SRCALPHA)
        self.image.convert()   # speeds up blitting
        self.image.fill((0, 0, 0, 0))
        # Calculate total pipe body pieces with extra space for oscillation
        # Ensure pipes are long enough to cover screen even when oscillating
        total_pipe_body_pieces = int(
            (WIN_HEIGHT -                  # fill window from top to bottom
             4 * Bird.HEIGHT -             # make room for bird to fit through (increased gap)
             3 * PipePair.PIECE_HEIGHT +    # 2 end pieces + 1 body piece
             3 * PipePair.OSCILLATION_AMPLITUDE) /  # Add more space for oscillation
            PipePair.PIECE_HEIGHT          # to get number of pipe pieces
        )
        self.bottom_pieces = randint(1, total_pipe_body_pieces)
        self.top_pieces = total_pipe_body_pieces - self.bottom_pieces

        # bottom pipe
        for i in range(1, self.bottom_pieces + 1):
            piece_pos = (0, WIN_HEIGHT - i*PipePair.PIECE_HEIGHT)
            self.image.blit(pipe_body_img, piece_pos)
        bottom_pipe_end_y = WIN_HEIGHT - self.bottom_height_px
        bottom_end_piece_pos = (0, bottom_pipe_end_y - PipePair.PIECE_HEIGHT)
        self.image.blit(pipe_end_img, bottom_end_piece_pos)

        # top pipe
        for i in range(self.top_pieces):
            self.image.blit(pipe_body_img, (0, i * PipePair.PIECE_HEIGHT))
        top_pipe_end_y = self.top_height_px
        self.image.blit(pipe_end_img, (0, top_pipe_end_y))

        # compensate for added end pieces
        self.top_pieces += 1
        self.bottom_pieces += 1

        # for collision detection
        self.mask = pygame.mask.from_surface(self.image)

    @property
    def top_height_px(self):
        """Get the top pipe's height, in pixels."""
        return self.top_pieces * PipePair.PIECE_HEIGHT

    @property
    def bottom_height_px(self):
        """Get the bottom pipe's height, in pixels."""
        return self.bottom_pieces * PipePair.PIECE_HEIGHT

    @property
    def visible(self):
        """Get whether this PipePair on screen, visible to the player."""
        return -PipePair.WIDTH < self.x < WIN_WIDTH

    @property
    def rect(self):
        """Get the Rect which contains this PipePair."""
        return Rect(self.x, self.y, PipePair.WIDTH, WIN_HEIGHT)

    def update(self, delta_frames=1, game_mode=0):
        """Update the PipePair's position.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        game_mode: The current game mode (0 for medium, 1 for hard).
        """
        self.x -= ANIMATION_SPEED * frames_to_msec(delta_frames)
        
        # In hard mode, make pipes oscillate vertically
        if game_mode == 1:
            time_ms = pygame.time.get_ticks() + self.oscillation_offset
            self.y = math.sin(time_ms * PipePair.OSCILLATION_SPEED) * PipePair.OSCILLATION_AMPLITUDE
            # Ensure pipes don't go beyond screen boundaries
            # Calculate the available space for pipe movement
            available_space = WIN_HEIGHT - (self.top_height_px + self.bottom_height_px + 4 * Bird.HEIGHT)
            # Ensure pipes don't go above screen or below available space
            self.y = max(-PipePair.OSCILLATION_AMPLITUDE, min(self.y, available_space + PipePair.OSCILLATION_AMPLITUDE))

    def collides_with(self, bird):
        """Get whether the bird collides with a pipe in this PipePair.

        Arguments:
        bird: The Bird which should be tested for collision with this
            PipePair.
        """
        return pygame.sprite.collide_mask(self, bird)


def load_images():
    """Load all images required by the game and return a dict of them.

    The returned dict has the following keys:
    background: The game's background image.
    bird-wingup: An image of the bird with its wing pointing upward.
        Use this and bird-wingdown to create a flapping bird.
    bird-wingdown: An image of the bird with its wing pointing downward.
        Use this and bird-wingup to create a flapping bird.
    pipe-end: An image of a pipe's end piece (the slightly wider bit).
        Use this and pipe-body to make pipes.
    pipe-body: An image of a slice of a pipe's body.  Use this and
        pipe-body to make pipes.
    """

    def load_image(img_file_name):
        """Return the loaded pygame image with the specified file name.

        This function looks for images in the game's images folder
        (dirname(__file__)/images/). All images are converted before being
        returned to speed up blitting.

        Arguments:
        img_file_name: The file name (including its extension, e.g.
            '.png') of the required image, without a file path.
        """
        # Look for images relative to this script, so we don't have to "cd" to
        # the script's directory before running it.
        # See also: https://github.com/TimoWilken/flappy-bird-pygame/pull/3
        file_name = os.path.join(os.path.dirname(__file__),
                                 'images', img_file_name)
        img = pygame.image.load(file_name)
        img.convert()
        return img

    return {'background': load_image('background.png'),
            'pipe-end': load_image('pipe_end.png'),
            'pipe-body': load_image('pipe_body.png'),
            # images for animating the flapping bird -- animated GIFs are
            # not supported in pygame
            'bird-wingup': load_image('bird_wing_up.png'),
            'bird-wingdown': load_image('bird_wing_down.png')}


def frames_to_msec(frames, fps=FPS):
    """Convert frames to milliseconds at the specified framerate.

    Arguments:
    frames: How many frames to convert to milliseconds.
    fps: The framerate to use for conversion.  Default: FPS.
    """
    return 1000.0 * frames / fps


def msec_to_frames(milliseconds, fps=FPS):
    """Convert milliseconds to frames at the specified framerate.

    Arguments:
    milliseconds: How many milliseconds to convert to frames.
    fps: The framerate to use for conversion.  Default: FPS.
    """
    return fps * milliseconds / 1000.0


def main():
    """The application's entry point.

    If someone executes this module (instead of importing it, for
    example), this function is called.
    """

    pygame.init()

    display_surface = pygame.display.set_mode((WIN_WIDTH, WIN_HEIGHT))
    pygame.display.set_caption('Pygame Flappy Bird')

    clock = pygame.time.Clock()
    score_font = pygame.font.SysFont(None, 32, bold=True)  # default font
    button_font = pygame.font.SysFont(None, 48, bold=True)  # font for buttons
    weather_font = pygame.font.SysFont(None, 32, bold=True)  # font for weather display
    images = load_images()

    # Game states
    STATE_TITLE = 0
    STATE_GAME = 1
    state = STATE_TITLE

    # Game modes
    MODE_MEDIUM = 0
    MODE_HARD = 1
    game_mode = MODE_MEDIUM

    # Weather system
    WEATHER_SUNNY = 'sunny'
    WEATHER_RAINY = 'rainy'
    WEATHER_WINDY = 'windy'
    weather_states = [WEATHER_SUNNY, WEATHER_RAINY, WEATHER_WINDY]
    current_weather = WEATHER_SUNNY
    weather_change_interval = 10000  # Change weather every 10 seconds
    last_weather_change = pygame.time.get_ticks()

    # Create buttons
    button_width, button_height = 200, 50
    button_medium = Rect(WIN_WIDTH//2 - button_width//2, WIN_HEIGHT//2 - button_height - 20, button_width, button_height)
    button_hard = Rect(WIN_WIDTH//2 - button_width//2, WIN_HEIGHT//2, button_width, button_height)
    button_quit = Rect(WIN_WIDTH//2 - button_width//2, WIN_HEIGHT//2 + button_height + 20, button_width, button_height)

    # the bird stays in the same x position, so bird.x is a constant
    # center bird on screen
    bird = Bird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2),
                (images['bird-wingup'], images['bird-wingdown']))

    pipes = deque()

    frame_clock = 0  # this counter is only incremented if the game isn't paused
    score = 0
    done = paused = False
    while not done:
        clock.tick(FPS)

        if state == STATE_TITLE:
            # Handle title screen events
            for e in pygame.event.get():
                if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                    done = True
                    break
                elif e.type == MOUSEBUTTONUP:
                    mouse_pos = pygame.mouse.get_pos()
                    if button_medium.collidepoint(mouse_pos):
                        # Start medium mode
                        state = STATE_GAME
                        game_mode = MODE_MEDIUM
                        # Reset game state
                        bird = Bird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2),
                                    (images['bird-wingup'], images['bird-wingdown']))
                        pipes = deque()
                        score = 0
                        frame_clock = 0
                        # Reset weather
                        current_weather = WEATHER_SUNNY
                        last_weather_change = pygame.time.get_ticks()
                    elif button_hard.collidepoint(mouse_pos):
                        # Start hard mode
                        state = STATE_GAME
                        game_mode = MODE_HARD
                        # Reset game state
                        bird = Bird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2),
                                    (images['bird-wingup'], images['bird-wingdown']))
                        pipes = deque()
                        score = 0
                        frame_clock = 0
                        # Reset weather
                        current_weather = WEATHER_SUNNY
                        last_weather_change = pygame.time.get_ticks()
                    elif button_quit.collidepoint(mouse_pos):
                        # Quit game
                        done = True

            # Draw title screen
            for x in (0, WIN_WIDTH / 2):
                display_surface.blit(images['background'], (x, 0))

            # Draw buttons
            pygame.draw.rect(display_surface, (0, 255, 0), button_medium)
            pygame.draw.rect(display_surface, (255, 0, 0), button_hard)
            pygame.draw.rect(display_surface, (128, 128, 128), button_quit)

            # Draw button text
            medium_text = button_font.render('Medium', True, (0, 0, 0))
            hard_text = button_font.render('Hard', True, (0, 0, 0))
            quit_text = button_font.render('Quit', True, (0, 0, 0))
            display_surface.blit(medium_text, (button_medium.centerx - medium_text.get_width()//2, button_medium.centery - medium_text.get_height()//2))
            display_surface.blit(hard_text, (button_hard.centerx - hard_text.get_width()//2, button_hard.centery - hard_text.get_height()//2))
            display_surface.blit(quit_text, (button_quit.centerx - quit_text.get_width()//2, button_quit.centery - quit_text.get_height()//2))

            pygame.display.flip()
            continue

        # Handle this 'manually'.  If we used pygame.time.set_timer(),
        # pipe addition would be messed up when paused.
        if not (paused or frame_clock % msec_to_frames(PipePair.ADD_INTERVAL)):
            pp = PipePair(images['pipe-end'], images['pipe-body'])
            pipes.append(pp)

        # Weather system: change weather every 10 seconds
        if not paused and pygame.time.get_ticks() - last_weather_change > weather_change_interval:
            # Choose a new weather different from current
            new_weather = current_weather
            while new_weather == current_weather:
                new_weather = weather_states[randint(0, len(weather_states)-1)]
            current_weather = new_weather
            last_weather_change = pygame.time.get_ticks()
            
            # Apply weather effects to bird
            if current_weather == WEATHER_RAINY:
                bird.gravity = Bird.DEFAULT_GRAVITY * 1.5  # Increase gravity in rainy weather
            else:
                bird.gravity = Bird.DEFAULT_GRAVITY  # Reset to default gravity

        for e in pygame.event.get():
            if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                done = True
                break
            elif e.type == KEYUP and e.key in (K_PAUSE, K_p):
                paused = not paused
            elif e.type == MOUSEBUTTONUP or (e.type == KEYUP and
                    e.key in (K_UP, K_RETURN, K_SPACE)):
                bird.jump()

        if paused:
            continue  # don't draw anything

        # check for collisions
        pipe_collision = any(p.collides_with(bird) for p in pipes)
        if pipe_collision or 0 >= bird.y or bird.y >= WIN_HEIGHT - Bird.HEIGHT:
            state = STATE_TITLE  # Return to title screen on game over

        for x in (0, WIN_WIDTH / 2):
            display_surface.blit(images['background'], (x, 0))

        while pipes and not pipes[0].visible:
            pipes.popleft()

        for p in pipes:
            p.update(game_mode=game_mode)
            display_surface.blit(p.image, p.rect)

        bird.update(weather=current_weather)
        display_surface.blit(bird.image, bird.rect)

        # update and display score
        for p in pipes:
            if p.x + PipePair.WIDTH < bird.x and not p.score_counted:
                score += 1
                p.score_counted = True

        score_surface = score_font.render(str(score), True, (255, 255, 255))
        score_x = WIN_WIDTH/2 - score_surface.get_width()/2
        display_surface.blit(score_surface, (score_x, PipePair.PIECE_HEIGHT))

        # Display current weather at the bottom of the screen
        weather_text = weather_font.render(f'Weather: {current_weather.capitalize()}', True, (255, 255, 255))
        weather_x = WIN_WIDTH//2 - weather_text.get_width()//2
        weather_y = WIN_HEIGHT - weather_text.get_height() - 10
        display_surface.blit(weather_text, (weather_x, weather_y))

        pygame.display.flip()
        frame_clock += 1
    print('Game over! Score: %i' % score)
    pygame.quit()


if __name__ == '__main__':
    # If this module had been imported, __name__ would be 'flappybird'.
    # It was executed (e.g. by double-clicking the file), so call main.
    main()
