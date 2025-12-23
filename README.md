# Flappy Bird (Enhanced Version)

A clone of the popular app Flappy Bird, using Pygame, with additional features.

## Features Added

### 1. Game Modes
- **Normal Mode**: Original gameplay experience
- **Challenge Mode**: 
  - Obstacles appear faster (2 seconds interval instead of 3)
  - Random gravity and climb speed fluctuations
  - Extra obstacles appear when score reaches 10

### 2. Ghost Bird
- After each game over, a transparent ghost bird (30% opacity) appears in the next game
- Ghost bird replays the previous game's bird movements in real-time
- Ghost bird disappears when it reaches the end of the previous game's recorded data or when current game ends

## How to Play

1. Run the game
2. Use UP/DOWN arrows to select game mode
3. Press SPACE or RETURN to start
4. Control the bird with SPACE, RETURN, UP arrow, or mouse click
5. Avoid pipes and score as high as possible!

## Controls
- **UP/DOWN**: Select game mode
- **SPACE/RETURN/UP**: Make bird jump
- **P/Pause**: Pause game
- **ESC**: Quit game

## Game Modes

### Normal Mode
- Classic Flappy Bird gameplay
- Pipes appear every 3 seconds
- Consistent gravity and climb speed

### Challenge Mode
- Pipes appear every 2 seconds
- Random gravity and climb speed fluctuations
- Extra pipes appear when score reaches 10
- More challenging and unpredictable gameplay

## Ghost Bird Feature
- After each game ends, the next game will show a ghost bird
- Ghost bird has 30% opacity and follows the same path as the previous game's bird
- Ghost bird helps players learn from their previous attempts

## Requirements
- Python 3
- Pygame

## Running the Game
```bash
python flappybird.py
```

## Credits
- Original game concept by Dong Nguyen
- Pygame implementation by Timo Wilken
- Enhanced features by czh6591-arch
