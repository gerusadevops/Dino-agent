# Dino-Code

你好。This is my AI Project to make a computer learn how to play Dino here are the instructions to make it run.

## Requirements

- Python 3.9+
- pip (normally already Installed with python)
- Google Chrome 

## Run
Open a terminal in the root directory of this project and run the following commands

1. Install dependencies: `pip install -r requirements.txt`
2. Start the program with an agent: `python dino.py q3`

Agent options: `q`, `q2` (default), `q3`. Press `Ctrl+C` to stop.

## Output

- `learning/q_table*.json` — learned table, saved after every episode
- `logs/*.csv` — one row per episode (score, steps, speed, reward, ...)
