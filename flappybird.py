#! /usr/bin/env python3

"""Flappy Bird, implemented using Pygame."""

import math
import os
import random
from random import randint
from collections import deque

import pygame
from pygame.locals import *


FPS = 60
ANIMATION_SPEED = 0.18
WIN_WIDTH = 284 * 2
WIN_HEIGHT = 512


class Bird(pygame.sprite.Sprite):
    """Represents the bird controlled by the player.

    Attributes:
    x: The bird's X coordinate.
    y: The bird's Y coordinate.
    velocity_y: The bird's vertical velocity in pixels per millisecond.

    Constants:
    WIDTH: The width, in pixels, of the bird's image.
    HEIGHT: The height, in pixels, of the bird's image.
    GRAVITY: The gravity acceleration in pixels per millisecond^2.
    JUMP_VELOCITY: The initial upward velocity when jumping.
    MAX_VELOCITY: Maximum downward velocity.
    """

    WIDTH = HEIGHT = 32
    GRAVITY = 0.0025
    JUMP_VELOCITY = -0.45
    MAX_VELOCITY = 0.5

    def __init__(self, x, y, images):
        """Initialise a new Bird instance.

        Arguments:
        x: The bird's initial X coordinate.
        y: The bird's initial Y coordinate.
        images: A tuple containing the images used by this bird.
        """
        super(Bird, self).__init__()
        self.x, self.y = x, y
        self.velocity_y = 0
        self._img_wingup, self._img_wingdown = images
        self._mask_wingup = pygame.mask.from_surface(self._img_wingup)
        self._mask_wingdown = pygame.mask.from_surface(self._img_wingdown)

    def update(self, delta_frames=1, gravity_multiplier=1.0):
        """Update the bird's position using gravity physics.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        gravity_multiplier: Multiplier for gravity (for weather effects).
        """
        delta_msec = frames_to_msec(delta_frames)

        self.velocity_y += Bird.GRAVITY * gravity_multiplier * delta_msec

        if self.velocity_y > Bird.MAX_VELOCITY:
            self.velocity_y = Bird.MAX_VELOCITY

        self.y += self.velocity_y * delta_msec

    def jump(self):
        """Make the bird jump (flap)."""
        self.velocity_y = Bird.JUMP_VELOCITY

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

    def __init__(self, pipe_end_img, pipe_body_img):
        """Initialises a new random PipePair."""
        self.x = float(WIN_WIDTH - 1)
        self.score_counted = False

        self.image = pygame.Surface((PipePair.WIDTH, WIN_HEIGHT), SRCALPHA)
        self.image.convert()
        self.image.fill((0, 0, 0, 0))
        total_pipe_body_pieces = int(
            (WIN_HEIGHT -
             3 * Bird.HEIGHT -
             3 * PipePair.PIECE_HEIGHT) /
            PipePair.PIECE_HEIGHT
        )
        self.bottom_pieces = randint(1, total_pipe_body_pieces)
        self.top_pieces = total_pipe_body_pieces - self.bottom_pieces

        for i in range(1, self.bottom_pieces + 1):
            piece_pos = (0, WIN_HEIGHT - i * PipePair.PIECE_HEIGHT)
            self.image.blit(pipe_body_img, piece_pos)
        bottom_pipe_end_y = WIN_HEIGHT - self.bottom_height_px
        bottom_end_piece_pos = (0, bottom_pipe_end_y - PipePair.PIECE_HEIGHT)
        self.image.blit(pipe_end_img, bottom_end_piece_pos)

        for i in range(self.top_pieces):
            self.image.blit(pipe_body_img, (0, i * PipePair.PIECE_HEIGHT))
        top_pipe_end_y = self.top_height_px
        self.image.blit(pipe_end_img, (0, top_pipe_end_y))

        self.top_pieces += 1
        self.bottom_pieces += 1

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

    def update(self, delta_frames=1, speed_multiplier=1.0):
        """Update the PipePair's position.

        Arguments:
        delta_frames: The number of frames elapsed since this method was
            last called.
        speed_multiplier: Multiplier for movement speed (for weather effects).
        """
        self.x -= ANIMATION_SPEED * speed_multiplier * frames_to_msec(delta_frames)

    def collides_with(self, bird):
        """Get whether the bird collides with a pipe in this PipePair."""
        return pygame.sprite.collide_mask(self, bird)


class Weather:
    """Weather system for hard difficulty."""

    SUNNY = "Sunny"
    WINDY = "Windy"
    RAINY = "Rainy"

    ALL_WEATHERS = [SUNNY, WINDY, RAINY]
    WEATHER_NAMES = {
        SUNNY: "晴天",
        WINDY: "大风天",
        RAINY: "雨天"
    }

    CHANGE_INTERVAL = 10000

    def __init__(self):
        """Initialize weather system."""
        self.current = Weather.SUNNY
        self.last_change_time = pygame.time.get_ticks()

    def update(self):
        """Update weather, checking if it's time to change."""
        current_time = pygame.time.get_ticks()
        if current_time - self.last_change_time >= Weather.CHANGE_INTERVAL:
            self._change_weather()
            self.last_change_time = current_time

    def _change_weather(self):
        """Randomly change to a different weather."""
        new_weather = random.choice(Weather.ALL_WEATHERS)
        while new_weather == self.current and len(Weather.ALL_WEATHERS) > 1:
            new_weather = random.choice(Weather.ALL_WEATHERS)
        self.current = new_weather

    def get_gravity_multiplier(self):
        """Get the gravity multiplier based on current weather."""
        if self.current == Weather.RAINY:
            return 1.5
        return 1.0

    def get_speed_multiplier(self):
        """Get the pipe movement speed multiplier based on current weather."""
        if self.current == Weather.WINDY:
            return 0.5
        return 1.0

    def get_display_name(self):
        """Get the Chinese name of current weather."""
        return Weather.WEATHER_NAMES.get(self.current, self.current)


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


def get_chinese_font(size, bold=False):
    """Get a font that supports Chinese characters.

    Tries several common Chinese fonts on Windows, falls back to default.
    """
    chinese_fonts = [
        "Microsoft YaHei",
        "SimHei",
        "SimSun",
        "KaiTi",
        "NSimSun",
        "FangSong",
    ]
    for font_name in chinese_fonts:
        try:
            font = pygame.font.SysFont(font_name, size, bold=bold)
            test_surface = font.render("测试", True, (255, 255, 255))
            return font
        except Exception:
            continue
    return pygame.font.SysFont(None, size, bold=bold)


def draw_text_centered(surface, text, font, color, y):
    """Draw text centered on the screen."""
    text_surface = font.render(text, True, color)
    x = WIN_WIDTH / 2 - text_surface.get_width() / 2
    surface.blit(text_surface, (x, y))
    return text_surface.get_rect(topleft=(x, y))


def show_title_screen(display_surface, clock, images):
    """Show the title screen with difficulty selection.

    Returns:
        'normal' for normal difficulty, 'hard' for hard difficulty,
        or None if user quits.
    """
    title_font = get_chinese_font(64, bold=True)
    menu_font = get_chinese_font(48, bold=True)
    instruction_font = get_chinese_font(36)

    normal_button_rect = None
    hard_button_rect = None

    while True:
        for x in (0, WIN_WIDTH / 2):
            display_surface.blit(images['background'], (x, 0))

        draw_text_centered(display_surface, "Flappy Bird", title_font, (255, 255, 255), 100)
        draw_text_centered(display_surface, "选择难度", instruction_font, (255, 255, 255), 180)

        normal_button_rect = draw_text_centered(
            display_surface, "正常模式", menu_font, (0, 200, 0), 260
        )

        hard_button_rect = draw_text_centered(
            display_surface, "困难模式", menu_font, (200, 0, 0), 340
        )

        draw_text_centered(
            display_surface, "点击选择开始游戏", instruction_font, (255, 255, 255), 420
        )

        pygame.display.flip()
        clock.tick(FPS)

        for e in pygame.event.get():
            if e.type == QUIT:
                return None
            elif e.type == KEYUP and e.key == K_ESCAPE:
                return None
            elif e.type == MOUSEBUTTONUP:
                mouse_pos = e.pos
                if normal_button_rect.collidepoint(mouse_pos):
                    return 'normal'
                elif hard_button_rect.collidepoint(mouse_pos):
                    return 'hard'


def show_game_over_screen(display_surface, clock, images, score):
    """Show the game over screen.

    Returns:
        True to return to title, False to quit.
    """
    title_font = get_chinese_font(64, bold=True)
    score_font = get_chinese_font(48, bold=True)
    instruction_font = get_chinese_font(36)

    display_start_time = pygame.time.get_ticks()
    min_display_time = 2000

    while True:
        for x in (0, WIN_WIDTH / 2):
            display_surface.blit(images['background'], (x, 0))

        draw_text_centered(display_surface, "游戏结束", title_font, (255, 0, 0), 150)
        draw_text_centered(
            display_surface, f"得分: {score}", score_font, (255, 255, 255), 260
        )
        draw_text_centered(
            display_surface, "点击返回标题界面", instruction_font, (255, 255, 255), 380
        )

        pygame.display.flip()
        clock.tick(FPS)

        current_time = pygame.time.get_ticks()
        for e in pygame.event.get():
            if e.type == QUIT:
                return False
            elif e.type == KEYUP and e.key == K_ESCAPE:
                return False
            elif e.type == MOUSEBUTTONUP or (e.type == KEYUP):
                if current_time - display_start_time >= min_display_time:
                    return True


def run_game(display_surface, clock, images, difficulty):
    """Run the main game loop.

    Returns:
        (game_over, score) where game_over is True if player collided,
        or False if user quit during game.
    """
    score_font = get_chinese_font(32, bold=True)
    weather_font = get_chinese_font(28)

    bird = Bird(
        50, int(WIN_HEIGHT / 2 - Bird.HEIGHT / 2),
        (images['bird-wingup'], images['bird-wingdown'])
    )

    pipes = deque()
    weather = Weather()

    frame_clock = 0
    score = 0
    done = paused = False

    while not done:
        clock.tick(FPS)

        if difficulty == 'hard':
            weather.update()

        speed_multiplier = 1.0
        gravity_multiplier = 1.0
        if difficulty == 'hard':
            speed_multiplier = weather.get_speed_multiplier()
            gravity_multiplier = weather.get_gravity_multiplier()

        adjusted_add_interval = PipePair.ADD_INTERVAL
        if difficulty == 'hard' and weather.current == Weather.WINDY:
            adjusted_add_interval = PipePair.ADD_INTERVAL / 0.5

        if not (paused or frame_clock % msec_to_frames(adjusted_add_interval)):
            pp = PipePair(images['pipe-end'], images['pipe-body'])
            pipes.append(pp)

        for e in pygame.event.get():
            if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                return (False, score)
            elif e.type == KEYUP and e.key in (K_PAUSE, K_p):
                paused = not paused
            elif e.type == MOUSEBUTTONUP or (e.type == KEYUP and
                    e.key in (K_UP, K_RETURN, K_SPACE)):
                bird.jump()

        if paused:
            continue

        pipe_collision = any(p.collides_with(bird) for p in pipes)
        if pipe_collision or bird.y <= 0 or bird.y >= WIN_HEIGHT - Bird.HEIGHT:
            done = True

        for x in (0, WIN_WIDTH / 2):
            display_surface.blit(images['background'], (x, 0))

        while pipes and not pipes[0].visible:
            pipes.popleft()

        for p in pipes:
            p.update(speed_multiplier=speed_multiplier)
            display_surface.blit(p.image, p.rect)

        bird.update(gravity_multiplier=gravity_multiplier)
        display_surface.blit(bird.image, bird.rect)

        for p in pipes:
            if p.x + PipePair.WIDTH < bird.x and not p.score_counted:
                score += 1
                p.score_counted = True

        score_surface = score_font.render(str(score), True, (255, 255, 255))
        score_x = WIN_WIDTH / 2 - score_surface.get_width() / 2
        display_surface.blit(score_surface, (score_x, PipePair.PIECE_HEIGHT))

        if difficulty == 'hard':
            weather_text = f"天气: {weather.get_display_name()}"
            weather_surface = weather_font.render(weather_text, True, (255, 255, 255))
            weather_x = WIN_WIDTH / 2 - weather_surface.get_width() / 2
            weather_y = WIN_HEIGHT - 50
            display_surface.blit(weather_surface, (weather_x, weather_y))

        pygame.display.flip()
        frame_clock += 1

    return (True, score)


def main():
    """The application's entry point."""

    pygame.init()

    display_surface = pygame.display.set_mode((WIN_WIDTH, WIN_HEIGHT))
    pygame.display.set_caption('Pygame Flappy Bird')

    clock = pygame.time.Clock()
    images = load_images()

    while True:
        difficulty = show_title_screen(display_surface, clock, images)

        if difficulty is None:
            break

        game_over, score = run_game(display_surface, clock, images, difficulty)

        if not game_over:
            break

        return_to_title = show_game_over_screen(display_surface, clock, images, score)

        if not return_to_title:
            break

    pygame.quit()


if __name__ == '__main__':
    main()
