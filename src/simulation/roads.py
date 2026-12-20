"""Pace presets shared by training, playback and manual driving."""
import numpy as np

PACES = {"city": 12., "highway": 18., "express": 24.}


def set_pace(env, pace, *, reset=False):
    """Keep discrete speed actions centred on the chosen road speed."""
    ego = env.vehicle
    ego.target_speeds = np.linspace(pace - 4, pace + 4, 5)
    ego.speed_index = 2
    ego.target_speed = pace
    env.config["reward_speed_range"] = [pace - 4, pace + 4]
    if reset:
        ego.speed = pace
    for i, vehicle in enumerate(env.road.vehicles):
        if vehicle is ego:
            continue
        vehicle.target_speed = pace * (.9 + .05 * (i % 3))
        if reset:
            vehicle.speed = vehicle.target_speed
