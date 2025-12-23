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
    msec_to_climb: The number of milliseconds left to climb, where a
        complete climb lasts Bird.CLIMB_DURATION milliseconds.
    mode: The game mode (normal or challenge)
    last_gravity_update: The last time gravity was updated for random fluctuation
    gravity_multiplier: The current gravity multiplier for random fluctuation

    Constants:
    WIDTH: The width, in pixels, of the bird's image.
    HEIGHT: The height, in pixels, of the bird's image.
    SINK_SPEED: With which speed, in pixels per millisecond, the bird
        descends in one second while not climbing.
    CLIMB_SPEED: With which speed, in pixels per millisecond, the bird
        ascends in one second while climbing, on average.  See also the
        Bird.update docstring.
    CLIMB_DURATION: The number of milliseconds it takes the bird to
        execute a complete climb.
    """

    WIDTH = HEIGHT = 32
    SINK_SPEED = 0.18
    CLIMB_SPEED = 0.3
    CLIMB_DURATION = 333.3

    def __init__(self, x, y, msec_to_climb, images, mode='normal'):
        """Initialise a new Bird instance.

        Arguments:
        x: The bird's initial X coordinate.
        y: The bird's initial Y coordinate.
        msec_to_climb: The number of milliseconds left to climb, where a
            complete climb lasts Bird.CLIMB_DURATION milliseconds.  Use
            this if you want the bird to make a (small?) climb at the
            very beginning of the game.
        images: A tuple containing the images used by this bird.  It
            must contain the following images, in the following order:
                0. image of the bird with its wing pointing upward
                1. image of the bird with its wing pointing downward
        mode: The game mode (normal or challenge)
        """
        super(Bird, self).__init__()
        self.x, self.y = x, y
        self.msec_to_climb = msec_to_climb
        self._img_wingup, self._img_wingdown = images
        self._mask_wingup = pygame.mask.from_surface(self._img_wingup)
        self._mask_wingdown = pygame.mask.from_surface(self._img_wingdown)
        self.mode = mode
        self.last_gravity_update = pygame.time.get_ticks()
        self.gravity_multiplier = 1.0

    def update(self, delta_frames=1):
        """Update the bird's position.

        This function uses the cosine function to achieve a smooth climb:
        In the first and last few frames, the bird climbs very little, in the
        middle of the climb, it climbs a lot.
        One complete climb lasts CLIMB_DURATION milliseconds, during which
        the bird ascends with an average speed of CLIMB_SPEED px/ms.
        This Bird's msec_to_climb attribute will automatically be
        decreased accordingly if it was > 0 when this method was called.

        In challenge mode, gravity has random fluctuations.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        """
        # Update gravity multiplier in challenge mode
        if self.mode == 'challenge':
            current_time = pygame.time.get_ticks()
            if current_time - self.last_gravity_update > 500:  # Update every 0.5 seconds
                self.gravity_multiplier = 0.5 + randint(0, 100)/100  # Random between 0.5 and 1.5
                self.last_gravity_update = current_time

        if self.msec_to_climb > 0:
            frac_climb_done = 1 - self.msec_to_climb/Bird.CLIMB_DURATION
            self.y -= (Bird.CLIMB_SPEED * frames_to_msec(delta_frames) *
                       (1 - math.cos(frac_climb_done * math.pi)))
            self.msec_to_climb -= frames_to_msec(delta_frames)
        else:
            sink_speed = Bird.SINK_SPEED * self.gravity_multiplier
            self.y += sink_speed * frames_to_msec(delta_frames)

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


class GhostBird(pygame.sprite.Sprite):
    """Represents the ghost bird that replays the previous game's actions.

    Attributes:
    x: The ghost bird's X coordinate.
    y: The ghost bird's Y coordinate.
    msec_to_climb: The number of milliseconds left to climb, where a
        complete climb lasts Bird.CLIMB_DURATION milliseconds.
    images: The images used for the ghost bird.
    opacity: The transparency level (0-255).
    is_active: Whether the ghost bird is currently visible.
    """

    WIDTH = HEIGHT = 32
    SINK_SPEED = 0.18
    CLIMB_SPEED = 0.3
    CLIMB_DURATION = 333.3

    def __init__(self, x, y, msec_to_climb, images):
        """Initialise a new GhostBird instance.

        Arguments:
        x: The ghost bird's initial X coordinate.
        y: The ghost bird's initial Y coordinate.
        msec_to_climb: The number of milliseconds left to climb, where a
            complete climb lasts Bird.CLIMB_DURATION milliseconds.
        images: A tuple containing the images used by this ghost bird.
        """
        super(GhostBird, self).__init__()
        self.x, self.y = x, y
        self.msec_to_climb = msec_to_climb
        self._img_wingup, self._img_wingdown = images
        self.opacity = 76  # 30% opacity (255 * 0.3 = 76.5)
        self.is_active = True

    def update(self, delta_frames=1):
        """Update the ghost bird's position.

        This function uses the same logic as the Bird class to update position.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        """
        if self.msec_to_climb > 0:
            frac_climb_done = 1 - self.msec_to_climb/GhostBird.CLIMB_DURATION
            self.y -= (GhostBird.CLIMB_SPEED * frames_to_msec(delta_frames) *
                       (1 - math.cos(frac_climb_done * math.pi)))
            self.msec_to_climb -= frames_to_msec(delta_frames)
        else:
            self.y += GhostBird.SINK_SPEED * frames_to_msec(delta_frames)

    @property
    def image(self):
        """Get a Surface containing this ghost bird's image with transparency."""
        if pygame.time.get_ticks() % 500 >= 250:
            img = self._img_wingup.copy()
        else:
            img = self._img_wingdown.copy()
        img.set_alpha(self.opacity)
        return img

    @property
    def rect(self):
        """Get the ghost bird's position, width, and height, as a pygame.Rect."""
        return Rect(self.x, self.y, GhostBird.WIDTH, GhostBird.HEIGHT)


class PipePair(pygame.sprite.Sprite):
    """Represents an obstacle.

    A PipePair has a top and a bottom pipe, and only between them can
    the bird pass -- if it collides with either part, the game is over.

    Attributes:
    x: The PipePair's X position.  This is a float, to make movement
        smoother.  Note that there is no y attribute, as it will only
        ever be 0.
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
    """

    WIDTH = 80
    PIECE_HEIGHT = 32
    ADD_INTERVAL = 3000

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
        self.score_counted = False

        self.image = pygame.Surface((PipePair.WIDTH, WIN_HEIGHT), SRCALPHA)
        self.image.convert()   # speeds up blitting
        self.image.fill((0, 0, 0, 0))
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
        return Rect(self.x, 0, PipePair.WIDTH, PipePair.PIECE_HEIGHT)

    def update(self, delta_frames=1):
        """Update the PipePair's position.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        """
        self.x -= ANIMATION_SPEED * frames_to_msec(delta_frames)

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
    title_font = pygame.font.SysFont(None, 48, bold=True)
    option_font = pygame.font.SysFont(None, 36, bold=True)
    images = load_images()

    # Variables for ghost bird replay
    previous_game_actions = []
    ghost_bird = None
    ghost_frame = 0
    ghost_active = False

    # Main game loop that allows multiple rounds
    while True:
        # Game mode selection
        mode = None
        while mode is None:
            clock.tick(FPS)
            display_surface.blit(images['background'], (0, 0))
            display_surface.blit(images['background'], (WIN_WIDTH/2, 0))

            # Title
            title_surface = title_font.render('Flappy Bird', True, (255, 255, 255))
            title_x = WIN_WIDTH/2 - title_surface.get_width()/2
            title_y = WIN_HEIGHT/4 - title_surface.get_height()/2
            display_surface.blit(title_surface, (title_x, title_y))

            # Options
            normal_surface = option_font.render('1. Normal Mode', True, (255, 255, 255))
            challenge_surface = option_font.render('2. Challenge Mode', True, (255, 255, 255))
            normal_x = WIN_WIDTH/2 - normal_surface.get_width()/2
            normal_y = WIN_HEIGHT/2 - normal_surface.get_height()/2
            challenge_x = WIN_WIDTH/2 - challenge_surface.get_width()/2
            challenge_y = WIN_HEIGHT/2 + challenge_surface.get_height()
            display_surface.blit(normal_surface, (normal_x, normal_y))
            display_surface.blit(challenge_surface, (challenge_x, challenge_y))

            pygame.display.flip()

            for e in pygame.event.get():
                if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                    pygame.quit()
                    return
                elif e.type == KEYUP and e.key == K_1:
                    mode = 'normal'
                elif e.type == KEYUP and e.key == K_2:
                    mode = 'challenge'
                elif e.type == MOUSEBUTTONUP:
                    mouse_x, mouse_y = e.pos
                    if normal_x <= mouse_x <= normal_x + normal_surface.get_width() and normal_y <= mouse_y <= normal_y + normal_surface.get_height():
                        mode = 'normal'
                    elif challenge_x <= mouse_x <= challenge_x + challenge_surface.get_width() and challenge_y <= mouse_y <= challenge_y + challenge_surface.get_height():
                        mode = 'challenge'

        # Game parameters based on mode
        if mode == 'challenge':
            PipePair.ADD_INTERVAL = 1500  # Faster pipe addition
            Bird.SINK_SPEED = 0.25  # Faster sinking
            Bird.CLIMB_SPEED = 0.4  # Faster climbing
            CHALLENGE_SCORE_THRESHOLD = 10
        else:
            PipePair.ADD_INTERVAL = 3000  # Original value
            Bird.SINK_SPEED = 0.18  # Original value
            Bird.CLIMB_SPEED = 0.3  # Original value
            CHALLENGE_SCORE_THRESHOLD = float('inf')

        # Create new bird
        bird = Bird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2), 2,
                    (images['bird-wingup'], images['bird-wingdown']), mode=mode)

        # Create ghost bird if there are previous actions
        if previous_game_actions and not ghost_active:
            ghost_bird = GhostBird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2), 2,
                                  (images['bird-wingup'], images['bird-wingdown']))
            ghost_frame = 0
            ghost_active = True

        pipes = deque()

        frame_clock = 0  # this counter is only incremented if the game isn't paused
        score = 0
        done = paused = False
        challenge_extra_obstacles = False
        current_game_actions = []  # To record current game actions

        while not done:
            clock.tick(FPS)

            # Handle this 'manually'.  If we used pygame.time.set_timer(),
            # pipe addition would be messed up when paused.
            if not (paused or frame_clock % msec_to_frames(PipePair.ADD_INTERVAL)):
                pp = PipePair(images['pipe-end'], images['pipe-body'])
                pipes.append(pp)

            # Challenge mode: add extra obstacles when score reaches threshold
            if mode == 'challenge' and score >= CHALLENGE_SCORE_THRESHOLD and not challenge_extra_obstacles:
                challenge_extra_obstacles = True
                # Add an extra pipe immediately
                pp = PipePair(images['pipe-end'], images['pipe-body'])
                pp.x = WIN_WIDTH - 100
                pipes.append(pp)

            for e in pygame.event.get():
                if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                    pygame.quit()
                    return
                elif e.type == KEYUP and e.key in (K_PAUSE, K_p):
                    paused = not paused
                elif e.type == MOUSEBUTTONUP or (e.type == KEYUP and
                        e.key in (K_UP, K_RETURN, K_SPACE)):
                    bird.msec_to_climb = Bird.CLIMB_DURATION
                    # Record the jump action
                    current_game_actions.append({'type': 'jump', 'frame': frame_clock})

            if paused:
                continue  # don't draw anything

            # check for collisions
            pipe_collision = any(p.collides_with(bird) for p in pipes)
            if pipe_collision or 0 >= bird.y or bird.y >= WIN_HEIGHT - Bird.HEIGHT:
                done = True
                previous_game_actions = current_game_actions  # Save current game actions for replay
                ghost_active = False  # Stop ghost bird
                break

            for x in (0, WIN_WIDTH / 2):
                display_surface.blit(images['background'], (x, 0))

            while pipes and not pipes[0].visible:
                pipes.popleft()

            for p in pipes:
                p.update()
                display_surface.blit(p.image, p.rect)

            bird.update()
            display_surface.blit(bird.image, bird.rect)

            # Update and draw ghost bird if active
            if ghost_bird and ghost_active:
                # Check if there's a jump action at current frame
                jump_at_this_frame = any(action['frame'] == ghost_frame for action in previous_game_actions)
                if jump_at_this_frame:
                    ghost_bird.msec_to_climb = GhostBird.CLIMB_DURATION

                ghost_bird.update()
                display_surface.blit(ghost_bird.image, ghost_bird.rect)
                ghost_frame += 1

            # update and display score
            for p in pipes:
                if p.x + PipePair.WIDTH < bird.x and not p.score_counted:
                    score += 1
                    p.score_counted = True

            score_surface = score_font.render(str(score), True, (255, 255, 255))
            score_x = WIN_WIDTH/2 - score_surface.get_width()/2
            display_surface.blit(score_surface, (score_x, PipePair.PIECE_HEIGHT))

            pygame.display.flip()
            frame_clock += 1
        print('Game over! Score: %i' % score)
        # Ask to play again
        play_again = False
        while not play_again:
            clock.tick(FPS)
            display_surface.blit(images['background'], (0, 0))
            display_surface.blit(images['background'], (WIN_WIDTH/2, 0))

            game_over_surface = title_font.render('Game Over!', True, (255, 255, 255))
            game_over_x = WIN_WIDTH/2 - game_over_surface.get_width()/2
            game_over_y = WIN_HEIGHT/4 - game_over_surface.get_height()/2
            display_surface.blit(game_over_surface, (game_over_x, game_over_y))

            score_surface = option_font.render('Score: %i' % score, True, (255, 255, 255))
            score_x = WIN_WIDTH/2 - score_surface.get_width()/2
            score_y = WIN_HEIGHT/2 - score_surface.get_height()/2
            display_surface.blit(score_surface, (score_x, score_y))

            play_again_surface = option_font.render('Press SPACE to play again', True, (255, 255, 255))
            play_again_x = WIN_WIDTH/2 - play_again_surface.get_width()/2
            play_again_y = WIN_HEIGHT/2 + score_surface.get_height()
            display_surface.blit(play_again_surface, (play_again_x, play_again_y))

            quit_surface = option_font.render('Press ESC to quit', True, (255, 255, 255))
            quit_x = WIN_WIDTH/2 - quit_surface.get_width()/2
            quit_y = play_again_y + play_again_surface.get_height()
            display_surface.blit(quit_surface, (quit_x, quit_y))

            pygame.display.flip()

            for e in pygame.event.get():
                if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                    pygame.quit()
                    return
                elif e.type == KEYUP and e.key == K_SPACE:
                    play_again = True
                    break


if __name__ == '__main__':
    # If this module had been imported, __name__ would be 'flappybird'.
    # It was executed (e.g. by double-clicking the file), so call main.
    main()
