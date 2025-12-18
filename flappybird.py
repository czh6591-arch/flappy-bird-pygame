#! /usr/bin/env python3

"""Flappy Bird, implemented using Pygame."""

import math
import os
from random import randint, uniform
from collections import deque

import pygame
from pygame.locals import *


FPS = 60
ANIMATION_SPEED = 0.18  # pixels per millisecond
WIN_WIDTH = 284 * 2     # BG image size: 284x512 px; tiled twice
WIN_HEIGHT = 512


class Bird(pygame.sprite.Sprite):
    """Represents the bird controlled by the player."""

    WIDTH = HEIGHT = 32
    GRAVITY = 0.0005  # Acceleration due to gravity
    FLAP_STRENGTH = -0.3  # Velocity change when flapping
    TERMINAL_VELOCITY = 0.5  # Maximum falling speed

    def __init__(self, x, y, msec_to_climb, images, mode='normal'):
        """Initialise a new Bird instance."""
        super(Bird, self).__init__()
        self.x, self.y = x, y
        self.velocity = 0  # Vertical velocity
        self._img_wingup, self._img_wingdown = images
        self._mask_wingup = pygame.mask.from_surface(self._img_wingup)
        self._mask_wingdown = pygame.mask.from_surface(self._img_wingdown)
        self.mode = mode
        self.last_y = y

    def flap(self):
        """Make the bird flap its wings."""
        self.velocity = Bird.FLAP_STRENGTH

    def update(self, delta_frames=1):
        """Update the bird's position with realistic gravity."""
        # Apply gravity
        gravity = Bird.GRAVITY
        if self.mode == 'challenge':
            gravity *= uniform(0.8, 1.2)  # Random gravity fluctuations for challenge mode
        self.velocity += gravity * frames_to_msec(delta_frames)
        
        # Limit terminal velocity
        self.velocity = min(self.velocity, Bird.TERMINAL_VELOCITY)
        
        # Update position
        self.y += self.velocity * frames_to_msec(delta_frames)
        
        # Add extra randomness for challenge mode
        if self.mode == 'challenge' and randint(0, 100) < 3:
            self.velocity += uniform(-0.05, 0.1)

    @property
    def image(self):
        """Get a Surface containing this bird's image."""
        if pygame.time.get_ticks() % 500 >= 250:
            return self._img_wingup
        else:
            return self._img_wingdown

    @property
    def mask(self):
        """Get a bitmask for use in collision detection."""
        if pygame.time.get_ticks() % 500 >= 250:
            return self._mask_wingup
        else:
            return self._mask_wingdown

    @property
    def rect(self):
        """Get the bird's position, width, and height, as a pygame.Rect."""
        return Rect(self.x, self.y, Bird.WIDTH, Bird.HEIGHT)


class PipePair(pygame.sprite.Sprite):
    """Represents an obstacle."""

    WIDTH = 80
    PIECE_HEIGHT = 32
    ADD_INTERVAL = 3000

    def __init__(self, pipe_end_img, pipe_body_img, mode='normal'):
        """Initialises a new random PipePair."""
        self.x = float(WIN_WIDTH - 1)
        self.score_counted = False
        self.mode = mode

        self.image = pygame.Surface((PipePair.WIDTH, WIN_HEIGHT), SRCALPHA)
        self.image.convert()   # speeds up blitting
        self.image.fill((0, 0, 0, 0))
        total_pipe_body_pieces = int(
            (WIN_HEIGHT -                  # fill window from top to bottom
             3 * Bird.HEIGHT -             # make room for bird to fit through
             3 * PipePair.PIECE_HEIGHT) /  # 2 end pieces + 1 body piece
            PipePair.PIECE_HEIGHT          # to get number of pipe pieces
        )
        
        # Add more randomness for challenge mode
        if self.mode == 'challenge':
            self.bottom_pieces = randint(1, total_pipe_body_pieces)
            # Add extra random offset for challenge mode
            self.bottom_pieces += randint(-2, 2)
            self.bottom_pieces = max(1, min(self.bottom_pieces, total_pipe_body_pieces))
        else:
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
        """Update the PipePair's position."""
        speed = ANIMATION_SPEED
        # Make pipes faster in challenge mode
        if self.mode == 'challenge':
            speed *= uniform(1.2, 1.8)
        self.x -= speed * frames_to_msec(delta_frames)

    def collides_with(self, bird):
        """Get whether the bird collides with a pipe in this PipePair."""
        return pygame.sprite.collide_mask(self, bird)


class GhostBird(Bird):
    """Represents a ghost bird that replays the previous game's actions."""
    
    def __init__(self, x, y, msec_to_climb, images, action_history):
        """Initialise a new GhostBird instance."""
        super(GhostBird, self).__init__(x, y, msec_to_climb, images)
        self.action_history = action_history.copy()
        self.current_action_index = 0
        self.alpha = 80  # 30% opacity
        
        # Create semi-transparent images
        self._img_wingup = self._make_transparent(self._img_wingup)
        self._img_wingdown = self._make_transparent(self._img_wingdown)
        
        self._mask_wingup = pygame.mask.from_surface(self._img_wingup)
        self._mask_wingdown = pygame.mask.from_surface(self._img_wingdown)

    def _make_transparent(self, img):
        """Make an image semi-transparent."""
        # Create a new surface with transparency
        transparent_img = pygame.Surface(img.get_size(), pygame.SRCALPHA)
        # Blit the original image with alpha
        transparent_img.blit(img, (0, 0))
        # Set the alpha value for the entire surface
        transparent_img.set_alpha(self.alpha)
        return transparent_img

    def update(self, delta_frames=1):
        """Update the ghost bird's position based on action history."""
        if self.current_action_index < len(self.action_history):
            # Get the next action from history
            action = self.action_history[self.current_action_index]
            if action == 'flap':
                self.flap()  # Use the new flap method instead of msec_to_climb
            self.current_action_index += 1
        
        # Update position normally
        super(GhostBird, self).update(delta_frames)



def load_images():
    """Load all images required by the game and return a dict of them."""

    def load_image(img_file_name):
        """Return the loaded pygame image with the specified file name."""
        file_name = os.path.join(os.path.dirname(__file__),
                                 'images', img_file_name)
        img = pygame.image.load(file_name)
        img.convert()
        return img

    return {'background': load_image('background.png'),
            'pipe-end': load_image('pipe_end.png'),
            'pipe-body': load_image('pipe_body.png'),
            'bird-wingup': load_image('bird_wing_up.png'),
            'bird-wingdown': load_image('bird_wing_down.png')}



def frames_to_msec(frames, fps=FPS):
    """Convert frames to milliseconds at the specified framerate."""
    return 1000.0 * frames / fps



def msec_to_frames(milliseconds, fps=FPS):
    """Convert milliseconds to frames at the specified framerate."""
    return fps * milliseconds / 1000.0


def show_mode_selection(screen, font, images):
    """Show the mode selection screen."""
    screen.fill((0, 0, 0))
    for x in (0, WIN_WIDTH / 2):
        screen.blit(images['background'], (x, 0))
    
    title_text = font.render('Flappy Bird', True, (255, 255, 255))
    title_x = WIN_WIDTH / 2 - title_text.get_width() / 2
    screen.blit(title_text, (title_x, 100))
    
    normal_text = font.render('Normal Mode (Press N)', True, (255, 255, 255))
    normal_x = WIN_WIDTH / 2 - normal_text.get_width() / 2
    screen.blit(normal_text, (normal_x, 200))
    
    challenge_text = font.render('Challenge Mode (Press C)', True, (255, 255, 255))
    challenge_x = WIN_WIDTH / 2 - challenge_text.get_width() / 2
    screen.blit(challenge_text, (challenge_x, 250))
    
    pygame.display.flip()
    
    # Wait for user input
    while True:
        for event in pygame.event.get():
            if event.type == QUIT or (event.type == KEYUP and event.key == K_ESCAPE):
                pygame.quit()
                import sys
                sys.exit()
            elif event.type == KEYUP and event.key == K_n:
                return 'normal'
            elif event.type == KEYUP and event.key == K_c:
                return 'challenge'


def main():
    """The application's entry point."""

    pygame.init()

    display_surface = pygame.display.set_mode((WIN_WIDTH, WIN_HEIGHT))
    pygame.display.set_caption('Pygame Flappy Bird')

    clock = pygame.time.Clock()
    score_font = pygame.font.SysFont(None, 32, bold=True)
    title_font = pygame.font.SysFont(None, 48, bold=True)
    images = load_images()

    previous_action_history = []
    game_number = 0

    while True:
        # Show mode selection screen
        mode = show_mode_selection(display_surface, title_font, images)
        
        # the bird stays in the same x position, so bird.x is a constant
        bird = Bird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2), 2,
                    (images['bird-wingup'], images['bird-wingdown']), mode)

        pipes = deque()
        frame_clock = 0
        score = 0
        done = paused = False
        last_pipe_add_time = 0  # Track when the last pipe was added
        
        # Initialize ghost bird if this is not the first game
        ghost_bird = None
        if game_number > 0 and previous_action_history:
            ghost_bird = GhostBird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2), 2,
                                    (images['bird-wingup'], images['bird-wingdown']),
                                    previous_action_history)
        
        # Reset action history for this game
        current_action_history = []
        
        # Initialize add_interval
        add_interval = PipePair.ADD_INTERVAL
        if mode == 'challenge':
            add_interval = int(add_interval * uniform(0.5, 0.8))

        while not done:
            clock.tick(FPS)

            # Handle events
            flap = False
            for e in pygame.event.get():
                if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                    done = True
                    pygame.quit()
                    import sys
                    sys.exit()
                elif e.type == KEYUP and e.key in (K_PAUSE, K_p):
                    paused = not paused
                elif e.type == MOUSEBUTTONUP or (e.type == KEYUP and
                        e.key in (K_UP, K_RETURN, K_SPACE)):
                    bird.flap()
                    flap = True
            
            # Record action
            current_action_history.append('flap' if flap else 'no_flap')

            if paused:
                continue

            # Add pipes at appropriate intervals
            if frame_clock - last_pipe_add_time >= msec_to_frames(add_interval):
                pp = PipePair(images['pipe-end'], images['pipe-body'], mode)
                pipes.append(pp)
                last_pipe_add_time = frame_clock
                # Update add_interval for next pipe (especially for challenge mode)
                add_interval = PipePair.ADD_INTERVAL
                if mode == 'challenge':
                    add_interval = int(add_interval * uniform(0.5, 0.8))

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

            # Update and draw ghost bird
            if ghost_bird:
                ghost_bird.update()
                display_surface.blit(ghost_bird.image, ghost_bird.rect)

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

            pygame.display.flip()
            frame_clock += 1
        
        # Save action history for next game
        previous_action_history = current_action_history
        game_number += 1
        print('Game over! Score: %i' % score)


if __name__ == '__main__':
    main()