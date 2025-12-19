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
    velocity_y: The bird's vertical velocity in pixels per millisecond.

    Constants:
    WIDTH: The width, in pixels, of the bird's image.
    HEIGHT: The height, in pixels, of the bird's image.
    GRAVITY: The gravitational acceleration in pixels per millisecond squared.
    JUMP_STRENGTH: The upward velocity applied when the bird jumps.
    TERMINAL_VELOCITY: The maximum downward velocity.
    """

    WIDTH = HEIGHT = 32
    GRAVITY = 0.0005
    JUMP_STRENGTH = -0.2
    TERMINAL_VELOCITY = 0.5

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
        self.velocity_y = 0
        self._img_wingup, self._img_wingdown = images
        self._mask_wingup = pygame.mask.from_surface(self._img_wingup)
        self._mask_wingdown = pygame.mask.from_surface(self._img_wingdown)

    def jump(self):
        """Make the bird jump by applying upward velocity."""
        self.velocity_y = Bird.JUMP_STRENGTH

    def update(self, delta_frames=1, weather='sunny'):
        """Update the bird's position.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        weather: Current weather condition affecting physics.
        """
        # Apply gravity
        if weather == 'rainy':
            # Rain increases gravity
            self.velocity_y += Bird.GRAVITY * 1.5 * frames_to_msec(delta_frames)
        else:
            self.velocity_y += Bird.GRAVITY * frames_to_msec(delta_frames)

        # Limit terminal velocity
        if self.velocity_y > Bird.TERMINAL_VELOCITY:
            self.velocity_y = Bird.TERMINAL_VELOCITY

        # Update position
        self.y += self.velocity_y * frames_to_msec(delta_frames)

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
    y: The PipePair's Y position for vertical oscillation in hard mode.
    oscillation_offset: Offset for oscillation timing.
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
    OSCILLATION_AMPLITUDE: The maximum vertical movement in pixels for hard mode.
    OSCILLATION_SPEED: The speed of vertical oscillation in hard mode.
    """

    WIDTH = 80
    PIECE_HEIGHT = 32
    ADD_INTERVAL = 3000
    OSCILLATION_AMPLITUDE = 80
    OSCILLATION_SPEED = 0.002

    def __init__(self, pipe_end_img, pipe_body_img):
        """Initialises a new random PipePair.

        The new PipePair will automatically be assigned an x attribute of
        float(WIN_WIDTH - 1).

        Arguments:
        pipe_end_img: The image to use to represent a pipe's end piece.
        pipe_body_img: The image to use to represent one horizontal slice
            of a pipe's body.
        """
        super(PipePair, self).__init__()
        self.x = float(WIN_WIDTH - 1)
        self.y = 0
        self.oscillation_offset = randint(0, 1000)
        self.score_counted = False

        # Create a taller surface to account for oscillation
        surface_height = WIN_HEIGHT + 2 * PipePair.OSCILLATION_AMPLITUDE
        self.image = pygame.Surface((PipePair.WIDTH, surface_height), SRCALPHA)
        self.image.convert()   # speeds up blitting
        self.image.fill((0, 0, 0, 0))
        total_pipe_body_pieces = int(
            (surface_height -                  # fill extended surface
             3 * Bird.HEIGHT -             # make room for bird to fit through
             3 * PipePair.PIECE_HEIGHT) /  # 2 end pieces + 1 body piece
            PipePair.PIECE_HEIGHT          # to get number of pipe pieces
        )
        self.bottom_pieces = randint(1, total_pipe_body_pieces)
        self.top_pieces = total_pipe_body_pieces - self.bottom_pieces

        # bottom pipe
        for i in range(1, self.bottom_pieces + 1):
            piece_pos = (0, surface_height - i*PipePair.PIECE_HEIGHT)
            self.image.blit(pipe_body_img, piece_pos)
        bottom_pipe_end_y = surface_height - self.bottom_height_px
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
        surface_height = WIN_HEIGHT + 2 * PipePair.OSCILLATION_AMPLITUDE
        return Rect(self.x, self.y - PipePair.OSCILLATION_AMPLITUDE, PipePair.WIDTH, surface_height)

    def update(self, delta_frames=1, game_mode='medium'):
        """Update the PipePair's position.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        game_mode: Current game difficulty mode (medium/hard).
        """
        self.x -= ANIMATION_SPEED * frames_to_msec(delta_frames)

        # Oscillate pipes in hard mode
        if game_mode == 'hard':
            time = pygame.time.get_ticks() + self.oscillation_offset
            self.y = PipePair.OSCILLATION_AMPLITUDE * math.sin(time * PipePair.OSCILLATION_SPEED)

    def collides_with(self, bird):
        """Get whether the bird collides with a pipe in this PipePair.

        Arguments:
        bird: The Bird which should be tested for collision with this
            PipePair.
        """
        # Adjust bird's position relative to pipe's y offset (accounting for extended surface)
        offset = (int(bird.x - self.x), int(bird.y - (self.y - PipePair.OSCILLATION_AMPLITUDE)))
        return self.mask.overlap(bird.mask, offset) is not None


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


def draw_button(surface, text, x, y, width, height, inactive_color, active_color, action=None):
    """Draw a button on the screen and handle mouse events."""
    mouse = pygame.mouse.get_pos()
    click = pygame.mouse.get_pressed()
    
    if x + width > mouse[0] > x and y + height > mouse[1] > y:
        pygame.draw.rect(surface, active_color, (x, y, width, height))
        if click[0] == 1 and action is not None:
            return action
    else:
        pygame.draw.rect(surface, inactive_color, (x, y, width, height))
    
    font = pygame.font.SysFont(None, 32, bold=True)
    text_surface = font.render(text, True, (255, 255, 255))
    text_rect = text_surface.get_rect()
    text_rect.center = (x + width/2, y + height/2)
    surface.blit(text_surface, text_rect)
    
    return None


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
    weather_font = pygame.font.SysFont(None, 24)
    images = load_images()

    # Game states: 'menu', 'playing'
    game_state = 'menu'
    game_mode = 'medium'  # 'medium' or 'hard'
    current_weather = 'sunny'
    weather_list = ['sunny', 'rainy', 'windy']
    last_weather_change = pygame.time.get_ticks()
    weather_change_interval = 10000  # 10 seconds
    
    bird = None
    pipes = deque()
    frame_clock = 0
    score = 0
    done = False
    
    while not done:
        clock.tick(FPS)
        current_time = pygame.time.get_ticks()

        # Handle weather changes
        if game_state == 'playing' and current_time - last_weather_change > weather_change_interval:
            current_weather = weather_list[randint(0, len(weather_list)-1)]
            last_weather_change = current_time

        for e in pygame.event.get():
            if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                done = True
                break
            elif game_state == 'playing':
                if e.type == MOUSEBUTTONUP or (e.type == KEYUP and
                        e.key in (K_UP, K_RETURN, K_SPACE)):
                    bird.jump()

        if game_state == 'menu':
            # Draw menu
            for x in (0, WIN_WIDTH / 2):
                display_surface.blit(images['background'], (x, 0))
            
            # Draw buttons
            button_width = 150
            button_height = 50
            button_y = WIN_HEIGHT / 2 - 100
            
            action = draw_button(display_surface, 'Medium', 
                                WIN_WIDTH/2 - button_width/2, button_y, 
                                button_width, button_height, 
                                (0, 100, 0), (0, 150, 0), 'medium')
            if action == 'medium':
                game_mode = 'medium'
                game_state = 'playing'
                bird = Bird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2),
                            (images['bird-wingup'], images['bird-wingdown']))
                pipes.clear()
                score = 0
                frame_clock = 0
                current_weather = 'sunny'
                last_weather_change = current_time
            
            button_y += 70
            action = draw_button(display_surface, 'Hard', 
                                WIN_WIDTH/2 - button_width/2, button_y, 
                                button_width, button_height, 
                                (100, 0, 0), (150, 0, 0), 'hard')
            if action == 'hard':
                game_mode = 'hard'
                game_state = 'playing'
                bird = Bird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2),
                            (images['bird-wingup'], images['bird-wingdown']))
                pipes.clear()
                score = 0
                frame_clock = 0
                current_weather = 'sunny'
                last_weather_change = current_time
            
            button_y += 70
            action = draw_button(display_surface, 'Quit', 
                                WIN_WIDTH/2 - button_width/2, button_y, 
                                button_width, button_height, 
                                (50, 50, 50), (100, 100, 100), 'quit')
            if action == 'quit':
                done = True

        elif game_state == 'playing':
            # Add new pipes
            if not frame_clock % msec_to_frames(PipePair.ADD_INTERVAL):
                pp = PipePair(images['pipe-end'], images['pipe-body'])
                pipes.append(pp)

            # Update pipes
            for p in pipes:
                p.update(game_mode=game_mode)

            # Update bird
            bird.update(weather=current_weather)
            
            # Add wind effect
            if current_weather == 'windy':
                bird.x += 0.1 * math.sin(current_time * 0.003)

            # Check collisions
            pipe_collision = any(p.collides_with(bird) for p in pipes)
            if pipe_collision or 0 >= bird.y or bird.y >= WIN_HEIGHT - Bird.HEIGHT:
                game_state = 'menu'

            # Draw everything
            for x in (0, WIN_WIDTH / 2):
                display_surface.blit(images['background'], (x, 0))

            # Remove invisible pipes
            while pipes and not pipes[0].visible:
                pipes.popleft()

            # Draw pipes
            for p in pipes:
                display_surface.blit(p.image, (p.x, p.y - PipePair.OSCILLATION_AMPLITUDE))

            # Draw bird
            display_surface.blit(bird.image, (bird.x, bird.y))

            # Update and display score
            for p in pipes:
                if p.x + PipePair.WIDTH < bird.x and not p.score_counted:
                    score += 1
                    p.score_counted = True

            score_surface = score_font.render(str(score), True, (255, 255, 255))
            score_x = WIN_WIDTH/2 - score_surface.get_width()/2
            display_surface.blit(score_surface, (score_x, PipePair.PIECE_HEIGHT))

            # Display current weather
            weather_text = f'Weather: {current_weather.capitalize()}'
            weather_surface = weather_font.render(weather_text, True, (255, 255, 255))
            weather_x = WIN_WIDTH/2 - weather_surface.get_width()/2
            display_surface.blit(weather_surface, (weather_x, WIN_HEIGHT - 30))

            frame_clock += 1

        pygame.display.flip()
    
    pygame.quit()


if __name__ == '__main__':
    # If this module had been imported, __name__ would be 'flappybird'.
    # It was executed (e.g. by double-clicking the file), so call main.
    main()
