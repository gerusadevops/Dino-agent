from __future__ import annotations

# Game variables, declared to the loop in `dino.py` through the agent.
TICK = 0.08  # seconds between decisions; below one 60 fps frame there is no new state
ALIVE_REWARD = 1.0  # reward for every tick alive
CRASH_PENALTY = -12.5  # scales as 1/TICK: -10 at 0.10 s kept the same trade-off

# Q-learning
ALPHA = 0.1
GAMMA = 0.9
EPSILON = 0.1
EPSILON_MIN = 0.01
EPSILON_DECAY = 0.95
