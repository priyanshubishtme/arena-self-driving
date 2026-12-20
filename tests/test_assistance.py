"""Checks for the optional playback guard, independent of learned Q-values."""
from types import SimpleNamespace

import pytest

from src.envs.actions import Action
from src.simulation.assistance import assist


def traffic(*neighbours):
    def vehicle(x, lane, speed):
        return SimpleNamespace(position=(x, lane*4), speed=speed, LENGTH=5,
                               target_lane_index=("a", "b", lane))
    ego = vehicle(100, 1, 24)
    return SimpleNamespace(config={"lanes_count":4}, vehicle=ego,
                           road=SimpleNamespace(vehicles=[ego, *[vehicle(*n) for n in neighbours]]))


@pytest.mark.parametrize("action", list(Action))
def test_unobstructed_actions(action):
    assert assist(traffic(), action) == action


def test_fast_approach_from_behind_blocks_merge():
    assert assist(traffic((65, 2, 35)), Action.LANE_RIGHT) == Action.IDLE


def test_obstacle_on_current_lane():
    scene = traffic((123, 1, 15), (99, 0, 22))
    assert assist(scene, Action.FASTER) == Action.SLOWER
    assert assist(scene, Action.LANE_LEFT) == Action.SLOWER
    assert assist(scene, Action.LANE_RIGHT) == Action.LANE_RIGHT


def test_prevent_crossing_two_lanes():
    scene = traffic()
    scene.vehicle.position = (100, 2.5)
    assert assist(scene, Action.LANE_RIGHT) == Action.IDLE



def test_assisted_pass_and_cooldown():
    scene = traffic((144, 1, 20), (102, 0, 21))
    scene.arena_pace = 24
    scene.time = 5.
    assert assist(scene, Action.SLOWER) == Action.LANE_RIGHT
    scene.vehicle.target_lane_index = ("a", "b", 2)
    scene.vehicle.position = (100, 8)
    scene.time = 7.
    assert assist(scene, Action.LANE_RIGHT) == Action.IDLE
    scene.time = 10.
    assert assist(scene, Action.LANE_RIGHT) == Action.LANE_RIGHT


def test_no_pass_between_fast_rear_traffic_and_occupied_lane():
    scene = traffic((144, 1, 20), (102, 0, 21), (65, 2, 35))
    scene.arena_pace = 24
    assert assist(scene, Action.SLOWER) == Action.SLOWER
