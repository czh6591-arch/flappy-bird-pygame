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

# Game modes
MODE_NORMAL = 'normal'
MODE_CHALLENGE = 'challenge'


class Bird(pygame.sprite.Sprite):
    """Represents the bird controlled by the player."""

    WIDTH = HEIGHT = 32
    GRAVITY = 0.0015  # 重力加速度
    JUMP_STRENGTH = -0.5  # 跳跃力度
    TERMINAL_VELOCITY = 0.8  # 终端速度（最大下降速度）

    def __init__(self, x, y, msec_to_climb, images, game_mode=MODE_NORMAL):
        """Initialise a new Bird instance."""
        super(Bird, self).__init__()
        self.x, self.y = x, y
        self.velocity = 0  # 垂直速度
        self._img_wingup, self._img_wingdown = images
        self._mask_wingup = pygame.mask.from_surface(self._img_wingup)
        self._mask_wingdown = pygame.mask.from_surface(self._img_wingdown)
        self.game_mode = game_mode
        
        # 如果有初始攀爬时间，应用初始跳跃
        if msec_to_climb > 0:
            self.velocity = Bird.JUMP_STRENGTH

    def update(self, delta_frames=1):
        """Update the bird's position using realistic physics."""
        # 应用重力
        self.velocity += Bird.GRAVITY * frames_to_msec(delta_frames)
        
        # 限制最大速度
        if self.velocity > Bird.TERMINAL_VELOCITY:
            self.velocity = Bird.TERMINAL_VELOCITY
        
        # 在挑战模式下添加一些随机波动
        if self.game_mode == MODE_CHALLENGE:
            self.velocity += uniform(-0.005, 0.005) * frames_to_msec(delta_frames)
        
        # 更新位置
        self.y += self.velocity * frames_to_msec(delta_frames)
        
        # 确保小鸟不会飞出屏幕顶部
        if self.y < 0:
            self.y = 0
            self.velocity = 0

    def jump(self):
        """Make the bird jump."""
        self.velocity = Bird.JUMP_STRENGTH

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
    CHALLENGE_ADD_INTERVAL = 2000  # Faster pipe addition in challenge mode
    EXTRA_OBSTACLE_THRESHOLD = 5  # Score threshold for extra obstacles in challenge mode

    def __init__(self, pipe_end_img, pipe_body_img, game_mode=MODE_NORMAL):
        """Initialises a new random PipePair."""
        self.x = float(WIN_WIDTH - 1)
        self.score_counted = False
        self.game_mode = game_mode

        self.image = pygame.Surface((PipePair.WIDTH, WIN_HEIGHT), SRCALPHA)
        self.image.convert()   # speeds up blitting
        self.image.fill((0, 0, 0, 0))
        total_pipe_body_pieces = int(
            (WIN_HEIGHT -                  # fill window from top to bottom
             3 * Bird.HEIGHT -             # make room for bird to fit through
             3 * PipePair.PIECE_HEIGHT) /  # 2 end pieces + 1 body piece
            PipePair.PIECE_HEIGHT          # to get number of pipe pieces
        )
        # More randomness in challenge mode
        if self.game_mode == MODE_CHALLENGE:
            self.bottom_pieces = randint(1, total_pipe_body_pieces - 2)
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
        # Faster animation in challenge mode
        speed = ANIMATION_SPEED
        if self.game_mode == MODE_CHALLENGE:
            speed = ANIMATION_SPEED * 1.5
        self.x -= speed * frames_to_msec(delta_frames)

    def collides_with(self, bird):
        """Get whether the bird collides with a pipe in this PipePair."""
        return pygame.sprite.collide_mask(self, bird)


class GhostBird(Bird):
    """Represents a ghost bird that replays previous game actions."""
    def __init__(self, x, y, images, action_log):
        super(GhostBird, self).__init__(x, y, 0, images)
        self.action_log = action_log
        self.current_frame = 0

    @property
    def image(self):
        """Get a transparent image of the bird."""
        img = super(GhostBird, self).image.copy()
        img.set_alpha(80)  # 30% transparency
        return img

    def update(self, delta_frames=1):
        """Update ghost bird position based on action log."""
        if self.current_frame < len(self.action_log):
            action = self.action_log[self.current_frame]
            if action == 'flap':
                self.jump()
            super(GhostBird, self).update(delta_frames)
            self.current_frame += 1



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


def show_mode_selection(display_surface, font, images):
    """Show mode selection screen and return selected mode."""
    selection_done = False
    selected_mode = MODE_NORMAL
    clock = pygame.time.Clock()

    while not selection_done:
        clock.tick(FPS)

        for e in pygame.event.get():
            if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                pygame.quit()
                exit()
            elif e.type == KEYUP:
                if e.key == K_UP or e.key == K_DOWN:
                    selected_mode = MODE_CHALLENGE if selected_mode == MODE_NORMAL else MODE_NORMAL
                elif e.key in (K_RETURN, K_SPACE):
                    selection_done = True

        # Draw background
        for x in (0, WIN_WIDTH / 2):
            display_surface.blit(images['background'], (x, 0))

        # Draw title
        title_text = font.render('Flappy Bird', True, (255, 255, 255))
        title_x = WIN_WIDTH / 2 - title_text.get_width() / 2
        display_surface.blit(title_text, (title_x, 100))

        # Draw mode options
        normal_text = font.render('Normal Mode', True, (255, 255, 255) if selected_mode == MODE_NORMAL else (128, 128, 128))
        challenge_text = font.render('Challenge Mode', True, (255, 255, 255) if selected_mode == MODE_CHALLENGE else (128, 128, 128))
        
        normal_x = WIN_WIDTH / 2 - normal_text.get_width() / 2
        challenge_x = WIN_WIDTH / 2 - challenge_text.get_width() / 2
        
        display_surface.blit(normal_text, (normal_x, 250))
        display_surface.blit(challenge_text, (challenge_x, 300))

        # Draw instructions
        instructions_text = font.render('Use arrow keys to select, Enter to start', True, (255, 255, 255))
        instructions_x = WIN_WIDTH / 2 - instructions_text.get_width() / 2
        display_surface.blit(instructions_text, (instructions_x, 400))

        pygame.display.flip()

    return selected_mode


def main():
    """The application's entry point."""

    pygame.init()

    display_surface = pygame.display.set_mode((WIN_WIDTH, WIN_HEIGHT))
    pygame.display.set_caption('Pygame Flappy Bird')

    clock = pygame.time.Clock()
    score_font = pygame.font.SysFont(None, 32, bold=True)  # default font
    title_font = pygame.font.SysFont(None, 48, bold=True)
    images = load_images()

    previous_action_log = []

    while True:  # Main game loop
        # Show mode selection
        selected_mode = show_mode_selection(display_surface, title_font, images)

        # Initialize game
        bird = Bird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2), 2,
                    (images['bird-wingup'], images['bird-wingdown']), selected_mode)

        # Create ghost bird if there's a previous action log
        ghost_bird = None
        if previous_action_log:
            ghost_bird = GhostBird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2),
                                    (images['bird-wingup'], images['bird-wingdown']),
                                    previous_action_log)

        pipes = deque()
        frame_clock = 0
        score = 0
        done = paused = False
        current_action_log = []

        while not done:
            clock.tick(FPS)

            # Handle events
            flap = False
            for e in pygame.event.get():
                if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                    done = True
                    pygame.quit()
                    exit()
                elif e.type == KEYUP and e.key in (K_PAUSE, K_p):
                    paused = not paused
                elif e.type == MOUSEBUTTONUP or (e.type == KEYUP and
                        e.key in (K_UP, K_RETURN, K_SPACE)):
                    bird.jump()
                    flap = True

            # Log action
            current_action_log.append('flap' if flap else 'no_flap')

            if paused:
                continue

            # Add pipes based on game mode
            if selected_mode == MODE_NORMAL:
                add_interval = PipePair.ADD_INTERVAL
            else:
                add_interval = PipePair.CHALLENGE_ADD_INTERVAL
                # In challenge mode, make pipe addition interval more random
                add_interval = int(add_interval * uniform(0.8, 1.2))
                # In challenge mode, add extra obstacles when score reaches threshold
                if score >= PipePair.EXTRA_OBSTACLE_THRESHOLD:
                    add_interval = int(add_interval * 0.8)  # Even faster pipe addition
            
            if not frame_clock % msec_to_frames(add_interval):
                pp = PipePair(images['pipe-end'], images['pipe-body'], selected_mode)
                pipes.append(pp)

            # Check for collisions
            pipe_collision = any(p.collides_with(bird) for p in pipes)
            if pipe_collision or 0 >= bird.y or bird.y >= WIN_HEIGHT - Bird.HEIGHT:
                done = True

            # Draw background
            for x in (0, WIN_WIDTH / 2):
                display_surface.blit(images['background'], (x, 0))

            # Remove invisible pipes
            while pipes and not pipes[0].visible:
                pipes.popleft()

            # Update and draw pipes
            for p in pipes:
                p.update()
                display_surface.blit(p.image, p.rect)

            # Update and draw ghost bird
            if ghost_bird:
                ghost_bird.update()
                display_surface.blit(ghost_bird.image, ghost_bird.rect)

            # Update and draw bird
            bird.update()
            display_surface.blit(bird.image, bird.rect)

            # Update and display score
            for p in pipes:
                if p.x + PipePair.WIDTH < bird.x and not p.score_counted:
                    score += 1
                    p.score_counted = True

            score_surface = score_font.render(str(score), True, (255, 255, 255))
            score_x = WIN_WIDTH/2 - score_surface.get_width()/2
            display_surface.blit(score_surface, (score_x, PipePair.PIECE_HEIGHT))

            pygame.display.flip()
            frame_clock += 1

        # Save action log for next game
        previous_action_log = current_action_log


if __name__ == '__main__':
    main()