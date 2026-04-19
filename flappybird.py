#! /usr/bin/env python3

"""Flappy Bird, implemented using Pygame with recording and playback features."""

import math
import os
import json
import random
from datetime import datetime
from collections import deque

import pygame
from pygame.locals import *


FPS = 60
ANIMATION_SPEED = 0.18
WIN_WIDTH = 284 * 2
WIN_HEIGHT = 512
RECORD_FOLDER = os.path.join(os.path.dirname(__file__), 'record')


class GameState:
    TITLE = 'title'
    PLAYING = 'playing'
    PLAYBACK = 'playback'
    GAME_OVER = 'game_over'
    FILE_SELECT = 'file_select'


class Bird(pygame.sprite.Sprite):
    WIDTH = HEIGHT = 32
    SINK_SPEED = 0.18
    CLIMB_SPEED = 0.3
    CLIMB_DURATION = 333.3

    def __init__(self, x, y, msec_to_climb, images):
        super(Bird, self).__init__()
        self.x, self.y = x, y
        self.msec_to_climb = msec_to_climb
        self._img_wingup, self._img_wingdown = images
        self._mask_wingup = pygame.mask.from_surface(self._img_wingup)
        self._mask_wingdown = pygame.mask.from_surface(self._img_wingdown)

    def update(self, delta_frames=1):
        if self.msec_to_climb > 0:
            frac_climb_done = 1 - self.msec_to_climb/Bird.CLIMB_DURATION
            self.y -= (Bird.CLIMB_SPEED * frames_to_msec(delta_frames) *
                       (1 - math.cos(frac_climb_done * math.pi)))
            self.msec_to_climb -= frames_to_msec(delta_frames)
        else:
            self.y += Bird.SINK_SPEED * frames_to_msec(delta_frames)

    @property
    def image(self):
        if pygame.time.get_ticks() % 500 >= 250:
            return self._img_wingup
        else:
            return self._img_wingdown

    @property
    def mask(self):
        if pygame.time.get_ticks() % 500 >= 250:
            return self._mask_wingup
        else:
            return self._mask_wingdown

    @property
    def rect(self):
        return Rect(self.x, self.y, Bird.WIDTH, Bird.HEIGHT)


class PipePair(pygame.sprite.Sprite):
    WIDTH = 80
    PIECE_HEIGHT = 32
    ADD_INTERVAL = 3000

    def __init__(self, pipe_end_img, pipe_body_img, seed=None, index=None):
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
        
        if seed is not None and index is not None:
            rng = random.Random(hash((seed, index)) & 0xffffffff)
            self.bottom_pieces = rng.randint(1, total_pipe_body_pieces)
        else:
            self.bottom_pieces = random.randint(1, total_pipe_body_pieces)
        
        self.top_pieces = total_pipe_body_pieces - self.bottom_pieces
        self.pipe_index = index

        for i in range(1, self.bottom_pieces + 1):
            piece_pos = (0, WIN_HEIGHT - i*PipePair.PIECE_HEIGHT)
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
        return self.top_pieces * PipePair.PIECE_HEIGHT

    @property
    def bottom_height_px(self):
        return self.bottom_pieces * PipePair.PIECE_HEIGHT

    @property
    def visible(self):
        return -PipePair.WIDTH < self.x < WIN_WIDTH

    @property
    def rect(self):
        return Rect(self.x, 0, PipePair.WIDTH, PipePair.PIECE_HEIGHT)

    def update(self, delta_frames=1):
        self.x -= ANIMATION_SPEED * frames_to_msec(delta_frames)

    def collides_with(self, bird):
        return pygame.sprite.collide_mask(self, bird)


class Button:
    def __init__(self, x, y, width, height, text, font, color=(0, 0, 0), hover_color=(50, 50, 50), text_color=(255, 255, 255)):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.font = font
        self.color = color
        self.hover_color = hover_color
        self.text_color = text_color

    def draw(self, surface):
        mouse_pos = pygame.mouse.get_pos()
        if self.rect.collidepoint(mouse_pos):
            pygame.draw.rect(surface, self.hover_color, self.rect)
        else:
            pygame.draw.rect(surface, self.color, self.rect)
        
        text_surface = self.font.render(self.text, True, self.text_color)
        text_rect = text_surface.get_rect(center=self.rect.center)
        surface.blit(text_surface, text_rect)

    def is_clicked(self, event):
        if event.type == MOUSEBUTTONUP:
            return self.rect.collidepoint(event.pos)
        return False


class Recording:
    def __init__(self):
        self.seed = random.randint(0, 1000000)
        self.inputs = []
        self.end_frame = None
        self.score = 0
        self.pipe_count = 0

    def add_input(self, frame):
        self.inputs.append(frame)

    def save(self, end_frame, score):
        self.end_frame = end_frame
        self.score = score
        
        if not os.path.exists(RECORD_FOLDER):
            os.makedirs(RECORD_FOLDER)
        
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        filename = os.path.join(RECORD_FOLDER, f'{timestamp}.route')
        
        data = {
            'seed': self.seed,
            'inputs': self.inputs,
            'end_frame': self.end_frame,
            'score': self.score
        }
        
        with open(filename, 'w') as f:
            json.dump(data, f)
        
        return filename

    @staticmethod
    def load(filename):
        with open(filename, 'r') as f:
            data = json.load(f)
        rec = Recording()
        rec.seed = data['seed']
        rec.inputs = data['inputs']
        rec.end_frame = data['end_frame']
        rec.score = data['score']
        return rec


def load_images():
    def load_image(img_file_name):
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
    return 1000.0 * frames / fps


def msec_to_frames(milliseconds, fps=FPS):
    return fps * milliseconds / 1000.0


def get_record_files():
    if not os.path.exists(RECORD_FOLDER):
        return []
    files = [f for f in os.listdir(RECORD_FOLDER) if f.endswith('.route')]
    files.sort(reverse=True)
    return files


class FlappyBirdGame:
    def __init__(self):
        pygame.init()
        self.display_surface = pygame.display.set_mode((WIN_WIDTH, WIN_HEIGHT))
        pygame.display.set_caption('Pygame Flappy Bird')
        self.clock = pygame.time.Clock()
        self.score_font = pygame.font.SysFont(None, 32, bold=True)
        self.title_font = pygame.font.SysFont(None, 64, bold=True)
        self.button_font = pygame.font.SysFont(None, 48)
        self.small_font = pygame.font.SysFont(None, 28)
        self.images = load_images()
        
        self.state = GameState.TITLE
        self.recording = None
        self.playback_data = None
        self.playback_input_index = 0
        self.frame_clock = 0
        self.score = 0
        self.bird = None
        self.pipes = None
        self.paused = False
        
        self._create_buttons()
        
    def _create_buttons(self):
        button_width = 320
        button_height = 60
        center_x = WIN_WIDTH // 2 - button_width // 2
        
        self.start_btn = Button(center_x, 200, button_width, button_height, 'Start', self.button_font)
        self.playback_btn = Button(center_x, 300, button_width, button_height, 'Playback', self.button_font)
        
        self.return_btn = Button(center_x, 300, button_width, button_height, 'Return to title', self.button_font)
        self.download_btn = Button(center_x, 400, button_width, button_height, 'Download record', self.button_font)
        
        self.back_btn = Button(center_x, 450, button_width, button_height, 'Back', self.button_font)

    def _init_game(self, seed=None):
        self.bird = Bird(50, int(WIN_HEIGHT/2 - Bird.HEIGHT/2), 2,
                        (self.images['bird-wingup'], self.images['bird-wingdown']))
        self.pipes = deque()
        self.frame_clock = 0
        self.score = 0
        self.paused = False
        self.pipe_count = 0

    def _add_pipe(self, seed=None):
        if seed is not None:
            pp = PipePair(self.images['pipe-end'], self.images['pipe-body'], seed, self.pipe_count)
        else:
            pp = PipePair(self.images['pipe-end'], self.images['pipe-body'])
        self.pipes.append(pp)
        self.pipe_count += 1

    def _update_game(self):
        if not (self.paused or self.frame_clock % msec_to_frames(PipePair.ADD_INTERVAL)):
            if self.state == GameState.PLAYBACK:
                self._add_pipe(self.playback_data.seed)
            elif self.state == GameState.PLAYING and self.recording:
                self._add_pipe(self.recording.seed)
            else:
                self._add_pipe()
        
        if self.state == GameState.PLAYBACK:
            if (self.playback_input_index < len(self.playback_data.inputs) and
                    self.frame_clock == self.playback_data.inputs[self.playback_input_index]):
                self.bird.msec_to_climb = Bird.CLIMB_DURATION
                self.playback_input_index += 1
        
        pipe_collision = any(p.collides_with(self.bird) for p in self.pipes)
        if pipe_collision or 0 >= self.bird.y or self.bird.y >= WIN_HEIGHT - Bird.HEIGHT:
            if self.state == GameState.PLAYING:
                self.state = GameState.GAME_OVER
                return
            elif self.state == GameState.PLAYBACK:
                self.state = GameState.TITLE
                return
        
        if self.state == GameState.PLAYBACK and self.frame_clock >= self.playback_data.end_frame:
            self.state = GameState.TITLE
            return
        
        for x in (0, WIN_WIDTH / 2):
            self.display_surface.blit(self.images['background'], (x, 0))
        
        while self.pipes and not self.pipes[0].visible:
            self.pipes.popleft()
        
        for p in self.pipes:
            p.update()
            self.display_surface.blit(p.image, p.rect)
        
        self.bird.update()
        self.display_surface.blit(self.bird.image, self.bird.rect)
        
        for p in self.pipes:
            if p.x + PipePair.WIDTH < self.bird.x and not p.score_counted:
                self.score += 1
                p.score_counted = True
        
        score_surface = self.score_font.render(str(self.score), True, (255, 255, 255))
        score_x = WIN_WIDTH/2 - score_surface.get_width()/2
        self.display_surface.blit(score_surface, (score_x, PipePair.PIECE_HEIGHT))
        
        pygame.display.flip()
        self.frame_clock += 1

    def _draw_title(self):
        for x in (0, WIN_WIDTH / 2):
            self.display_surface.blit(self.images['background'], (x, 0))
        
        title_surface = self.title_font.render('Flappy Bird', True, (255, 255, 255))
        title_rect = title_surface.get_rect(center=(WIN_WIDTH // 2, 100))
        self.display_surface.blit(title_surface, title_rect)
        
        self.start_btn.draw(self.display_surface)
        self.playback_btn.draw(self.display_surface)
        
        pygame.display.flip()

    def _draw_game_over(self):
        for x in (0, WIN_WIDTH / 2):
            self.display_surface.blit(self.images['background'], (x, 0))
        
        game_over_surface = self.title_font.render('Game Over', True, (255, 0, 0))
        game_over_rect = game_over_surface.get_rect(center=(WIN_WIDTH // 2, 100))
        self.display_surface.blit(game_over_surface, game_over_rect)
        
        score_surface = self.score_font.render(f'Score: {self.score}', True, (255, 255, 255))
        score_rect = score_surface.get_rect(center=(WIN_WIDTH // 2, 200))
        self.display_surface.blit(score_surface, score_rect)
        
        self.return_btn.draw(self.display_surface)
        self.download_btn.draw(self.display_surface)
        
        pygame.display.flip()

    def _draw_file_select(self):
        for x in (0, WIN_WIDTH / 2):
            self.display_surface.blit(self.images['background'], (x, 0))
        
        title_surface = self.title_font.render('Select Recording', True, (255, 255, 255))
        title_rect = title_surface.get_rect(center=(WIN_WIDTH // 2, 50))
        self.display_surface.blit(title_surface, title_rect)
        
        record_files = get_record_files()
        
        if not record_files:
            no_files_surface = self.small_font.render('No recordings found', True, (255, 255, 255))
            no_files_rect = no_files_surface.get_rect(center=(WIN_WIDTH // 2, 200))
            self.display_surface.blit(no_files_surface, no_files_rect)
        else:
            start_y = 100
            button_width = 400
            button_height = 40
            
            self.file_buttons = []
            for i, filename in enumerate(record_files[:8]):
                btn_x = WIN_WIDTH // 2 - button_width // 2
                btn_y = start_y + i * (button_height + 10)
                
                with open(os.path.join(RECORD_FOLDER, filename), 'r') as f:
                    data = json.load(f)
                    score = data.get('score', 0)
                
                display_text = f"{filename[:-6]} (Score: {score})"
                btn = Button(btn_x, btn_y, button_width, button_height, display_text, self.small_font)
                btn.filename = filename
                self.file_buttons.append(btn)
                btn.draw(self.display_surface)
        
        self.back_btn.draw(self.display_surface)
        pygame.display.flip()

    def run(self):
        done = False
        while not done:
            self.clock.tick(FPS)
            
            for e in pygame.event.get():
                if e.type == QUIT or (e.type == KEYUP and e.key == K_ESCAPE):
                    done = True
                    break
                
                if self.state == GameState.TITLE:
                    if self.start_btn.is_clicked(e):
                        self._init_game()
                        self.recording = Recording()
                        self.state = GameState.PLAYING
                    elif self.playback_btn.is_clicked(e):
                        self.state = GameState.FILE_SELECT
                
                elif self.state == GameState.PLAYING:
                    if e.type == KEYUP and e.key in (K_PAUSE, K_p):
                        self.paused = not self.paused
                    elif e.type == MOUSEBUTTONUP or (e.type == KEYUP and
                            e.key in (K_UP, K_RETURN, K_SPACE)):
                        if not self.paused:
                            self.bird.msec_to_climb = Bird.CLIMB_DURATION
                            if self.recording:
                                self.recording.add_input(self.frame_clock)
                
                elif self.state == GameState.GAME_OVER:
                    if self.return_btn.is_clicked(e):
                        self.state = GameState.TITLE
                    elif self.download_btn.is_clicked(e):
                        if self.recording:
                            filename = self.recording.save(self.frame_clock, self.score)
                            print(f'Recording saved to: {filename}')
                
                elif self.state == GameState.FILE_SELECT:
                    if self.back_btn.is_clicked(e):
                        self.state = GameState.TITLE
                    else:
                        if hasattr(self, 'file_buttons'):
                            for btn in self.file_buttons:
                                if btn.is_clicked(e):
                                    filepath = os.path.join(RECORD_FOLDER, btn.filename)
                                    self.playback_data = Recording.load(filepath)
                                    self.playback_input_index = 0
                                    self._init_game()
                                    self.state = GameState.PLAYBACK
                                    break
            
            if self.state == GameState.TITLE:
                self._draw_title()
            elif self.state == GameState.PLAYING or self.state == GameState.PLAYBACK:
                if self.paused:
                    continue
                self._update_game()
            elif self.state == GameState.GAME_OVER:
                self._draw_game_over()
            elif self.state == GameState.FILE_SELECT:
                self._draw_file_select()
        
        pygame.quit()


def main():
    game = FlappyBirdGame()
    game.run()


if __name__ == '__main__':
    main()
