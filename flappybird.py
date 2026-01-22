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
    velocity_y: The bird's vertical velocity.
    velocity_x: The bird's horizontal velocity (for wind effect).
    weather: The current weather affecting the bird.
    
    Constants:
    WIDTH: The width, in pixels, of the bird's image.
    HEIGHT: The height, in pixels, of the bird's image.
    GRAVITY: The gravitational acceleration in pixels per millisecond squared.
    JUMP_FORCE: The upward force applied when the bird jumps.
    MAX_FALL_SPEED: The maximum fall speed in pixels per millisecond.
    WIND_SPEED: The maximum horizontal speed from wind effect.
    """

    WIDTH = HEIGHT = 32
    GRAVITY = 0.001  # Default gravity
    JUMP_FORCE = -0.2  # Upward force when jumping
    MAX_FALL_SPEED = 0.4  # Maximum fall speed
    WIND_SPEED = 0.2  # Maximum horizontal speed from wind effect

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
        self.velocity_y = 0  # Vertical velocity
        self.velocity_x = 0  # Horizontal velocity (for wind effect)
        self.weather = 'sunny'  # Current weather
        self.wind_offset = 0  # Offset for wind oscillation
        self._img_wingup, self._img_wingdown = images
        self._mask_wingup = pygame.mask.from_surface(self._img_wingup)
        self._mask_wingdown = pygame.mask.from_surface(self._img_wingdown)

    def jump(self):
        """Make the bird jump."""
        self.velocity_y = Bird.JUMP_FORCE

    def update(self, delta_frames=1):
        """Update the bird's position using physics.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        """
        # Apply gravity
        if self.weather == 'rainy':
            self.velocity_y += Bird.GRAVITY * 1.5 * frames_to_msec(delta_frames)  # Increased gravity for rain
        else:
            self.velocity_y += Bird.GRAVITY * frames_to_msec(delta_frames)
            
        # Limit fall speed
        if self.velocity_y > Bird.MAX_FALL_SPEED:
            self.velocity_y = Bird.MAX_FALL_SPEED
            
        # Apply wind effect
        if self.weather == 'windy':
            self.wind_offset += 0.01 * frames_to_msec(delta_frames)
            self.velocity_x = Bird.WIND_SPEED * math.sin(self.wind_offset)
        else:
            self.velocity_x = 0
            
        # Update position
        self.y += self.velocity_y * frames_to_msec(delta_frames)
        self.x += self.velocity_x * frames_to_msec(delta_frames)
        # Keep bird within screen bounds horizontally
        if self.x < 0:
            self.x = 0
        elif self.x > WIN_WIDTH - Bird.WIDTH:
            self.x = WIN_WIDTH - Bird.WIDTH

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
    y: The PipePair's Y position for vertical movement in hard mode.
    image: A pygame.Surface which can be blitted to the display surface
        to display the PipePair.
    mask: A bitmask which excludes all pixels in self.image with a
        transparency greater than 127.  This can be used for collision
        detection.
    top_pieces: The number of pieces, including the end piece, in the
        top pipe.
    bottom_pieces: The number of pieces, including the end piece, in
        the bottom pipe.
    game_mode: The current game mode (medium or hard).
    oscillation_offset: The offset for vertical oscillation in hard mode.

    Constants:
    WIDTH: The width, in pixels, of a pipe piece.  Because a pipe is
        only one piece wide, this is also the width of a PipePair's
        image.
    PIECE_HEIGHT: The height, in pixels, of a pipe piece.
    ADD_INTERVAL: The interval, in milliseconds, in between adding new
        pipes.
    OSCILLATION_AMPLITUDE: The maximum vertical movement in hard mode.
    OSCILLATION_SPEED: The speed of vertical oscillation in hard mode.
    """

    WIDTH = 80
    PIECE_HEIGHT = 32
    ADD_INTERVAL = 3000
    OSCILLATION_AMPLITUDE = 50  # Maximum vertical movement in hard mode
    OSCILLATION_SPEED = 0.005  # Speed of vertical oscillation in hard mode

    def __init__(self, pipe_end_img, pipe_body_img, game_mode='medium'):
        """Initialises a new random PipePair.

        The new PipePair will automatically be assigned an x attribute of
        float(WIN_WIDTH - 1).

        Arguments:
        pipe_end_img: The image to use to represent a pipe's end piece.
        pipe_body_img: The image to use to represent one horizontal slice
            of a pipe's body.
        game_mode: The current game mode (medium or hard).
        """
        self.x = float(WIN_WIDTH - 1)
        self.y = 0  # Initial Y position
        self.score_counted = False
        self.game_mode = game_mode
        self.oscillation_offset = 0

        self.image = pygame.Surface((PipePair.WIDTH, WIN_HEIGHT), SRCALPHA)
        self.image.convert()   # speeds up blitting
        self.image.fill((0, 0, 0, 0))
        
        # Calculate pipe pieces with consideration for oscillation in hard mode
        if self.game_mode == 'hard':
            # In hard mode, pipes need to be longer to prevent露边 when oscillating
            # Reserve extra space for oscillation amplitude
            # We need to ensure that pipes are long enough to cover the screen even at maximum swing
            total_pipe_body_pieces = int(
                (WIN_HEIGHT -                  # fill window from top to bottom
                 3 * Bird.HEIGHT -             # make room for bird to fit through
                 3 * PipePair.PIECE_HEIGHT -   # 2 end pieces + 1 body piece
                 2 * PipePair.OSCILLATION_AMPLITUDE) /  # Reserve space for oscillation
                PipePair.PIECE_HEIGHT          # to get number of pipe pieces
            )
            # Ensure we have at least some pipe pieces
            if total_pipe_body_pieces < 2:
                total_pipe_body_pieces = 2
        else:
            total_pipe_body_pieces = int(
                (WIN_HEIGHT -                  # fill window from top to bottom
                 3 * Bird.HEIGHT -             # make room for bird to fit through
                 3 * PipePair.PIECE_HEIGHT) /  # 2 end pieces + 1 body piece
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

    def update(self, delta_frames=1):
        """Update the PipePair's position.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        """
        self.x -= ANIMATION_SPEED * frames_to_msec(delta_frames)
        
        # Oscillate vertically in hard mode
        if self.game_mode == 'hard':
            self.oscillation_offset += PipePair.OSCILLATION_SPEED * frames_to_msec(delta_frames)
            # Calculate new Y position using sine wave
            self.y = int(PipePair.OSCILLATION_AMPLITUDE * math.sin(self.oscillation_offset))
            # Ensure pipes don't go out of screen
            if self.y < -PipePair.OSCILLATION_AMPLITUDE:
                self.y = -PipePair.OSCILLATION_AMPLITUDE
            elif self.y > PipePair.OSCILLATION_AMPLITUDE:
                self.y = PipePair.OSCILLATION_AMPLITUDE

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
    title_font = pygame.font.SysFont(None, 64, bold=True)
    button_font = pygame.font.SysFont(None, 48, bold=True)
    images = load_images()

    # Title screen
    title_surface = title_font.render('Flappy Bird', True, (255, 255, 255))
    title_x = WIN_WIDTH/2 - title_surface.get_width()/2
    title_y = WIN_HEIGHT/3

    # Button dimensions
    button_width = 200
    button_height = 60
    button_spacing = 20

    # Medium button
    medium_button_rect = Rect(WIN_WIDTH/2 - button_width/2, title_y + 100, button_width, button_height)
    medium_button_text = button_font.render('Medium', True, (0, 0, 0))
    medium_button_text_x = medium_button_rect.centerx - medium_button_text.get_width()/2
    medium_button_text_y = medium_button_rect.centery - medium_button_text.get_height()/2

    # Hard button
    hard_button_rect = Rect(WIN_WIDTH/2 - button_width/2, title_y + 100 + button_height + button_spacing, button_width, button_height)
    hard_button_text = button_font.render('Hard', True, (0, 0, 0))
    hard_button_text_x = hard_button_rect.centerx - hard_button_text.get_width()/2
    hard_button_text_y = hard_button_rect.centery - hard_button_text.get_height()/2

    # Quit button
    quit_button_rect = Rect(WIN_WIDTH/2 - button_width/2, title_y + 100 + 2*(button_height + button_spacing), button_width, button_height)
    quit_button_text = button_font.render('Quit', True, (0, 0, 0))
    quit_button_text_x = quit_button_rect.centerx - quit_button_text.get_width()/2
    quit_button_text_y = quit_button_rect.centery - quit_button_text.get_height()/2

    # Show title screen
    show_title = True
    while show_title:
        clock.tick(FPS)
        for e in pygame.event.get():
            if e.type == QUIT:
                pygame.quit()
                return
            elif e.type == MOUSEBUTTONUP:
                mouse_pos = pygame.mouse.get_pos()
                if medium_button_rect.collidepoint(mouse_pos):
                    show_title = False
                    game_mode = 'medium'
                elif hard_button_rect.collidepoint(mouse_pos):
                    show_title = False
                    game_mode = 'hard'
                elif quit_button_rect.collidepoint(mouse_pos):
                    pygame.quit()
                    return

        # Draw title screen
        for x in (0, WIN_WIDTH / 2):
            display_surface.blit(images['background'], (x, 0))
        display_surface.blit(title_surface, (title_x, title_y))

        # Draw buttons
        pygame.draw.rect(display_surface, (255, 255, 255), medium_button_rect)
        pygame.draw.rect(display_surface, (0, 0, 0), medium_button_rect, 2)
        display_surface.blit(medium_button_text, (medium_button_text_x, medium_button_text_y))

        pygame.draw.rect(display_surface, (255, 255, 255), hard_button_rect)
        pygame.draw.rect(display_surface, (0, 0, 0), hard_button_rect, 2)
        display_surface.blit(hard_button_text, (hard_button_text_x, hard_button_text_y))

        pygame.draw.rect(display_surface, (255, 255, 255), quit_button_rect)
        pygame.draw.rect(display_surface, (0, 0, 0), quit_button_rect, 2)
        display_surface.blit(quit_button_text, (quit_button_text_x, quit_button_text_y))

        pygame.display.flip()

    # Game initialization
    bird = Bird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2),
                (images['bird-wingup'], images['bird-wingdown']))

    pipes = deque()

    frame_clock = 0  # this counter is only incremented if the game isn't paused
    score = 0
    done = paused = False
    
    # Weather system
    weather_options = ['sunny', 'rainy', 'windy']
    current_weather = 'sunny'
    last_weather_change = pygame.time.get_ticks()
    WEATHER_CHANGE_INTERVAL = 10000  # Change weather every 10 seconds
    while not done:
        clock.tick(FPS)

        # Handle this 'manually'.  If we used pygame.time.set_timer(),
        # pipe addition would be messed up when paused.
        if not (paused or frame_clock % msec_to_frames(PipePair.ADD_INTERVAL)):
            pp = PipePair(images['pipe-end'], images['pipe-body'], game_mode)
            pipes.append(pp)

        # Weather change logic
        if not paused and pygame.time.get_ticks() - last_weather_change > WEATHER_CHANGE_INTERVAL:
            # Change to a new weather (not the same as current)
            new_weather = current_weather
            while new_weather == current_weather:
                new_weather = weather_options[randint(0, len(weather_options)-1)]
            current_weather = new_weather
            bird.weather = current_weather
            last_weather_change = pygame.time.get_ticks()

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
            done = True

        for x in (0, WIN_WIDTH / 2):
            display_surface.blit(images['background'], (x, 0))

        while pipes and not pipes[0].visible:
            pipes.popleft()

        for p in pipes:
            p.update()
            display_surface.blit(p.image, p.rect)

        bird.update()
        display_surface.blit(bird.image, bird.rect)

        # update and display score
        for p in pipes:
            if p.x + PipePair.WIDTH < bird.x and not p.score_counted:
                score += 1
                p.score_counted = True

        score_surface = score_font.render(str(score), True, (255, 255, 255))
        score_x = WIN_WIDTH/2 - score_surface.get_width()/2
        display_surface.blit(score_surface, (score_x, PipePair.PIECE_HEIGHT))

        # Display current weather
        weather_text = {'sunny': 'Sunny', 'rainy': 'Rainy', 'windy': 'Windy'}[current_weather]
        weather_surface = score_font.render(weather_text, True, (255, 255, 255))
        weather_x = WIN_WIDTH/2 - weather_surface.get_width()/2
        weather_y = WIN_HEIGHT - 30
        display_surface.blit(weather_surface, (weather_x, weather_y))

        pygame.display.flip()
        frame_clock += 1
    print('Game over! Score: %i' % score)
    pygame.quit()


if __name__ == '__main__':
    # If this module had been imported, __name__ would be 'flappybird'.
    # It was executed (e.g. by double-clicking the file), so call main.
    main()
