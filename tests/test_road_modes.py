"""Ensure all three paces reach the simulator and survive discrete speed actions."""
import pytest

from backend.main import TrainingRequest, training_command
from scripts.train import build_scenario_schedule
from src.envs.state_builder import ROAD_SCENARIOS, total_discrete_states
from src.simulation.env_manager import EnvManager
from src.simulation.roads import PACES, set_pace


@pytest.mark.parametrize("name,pace", PACES.items())
def test_road_preset(name, pace, tmp_path):
    command = training_command(TrainingRequest(road=name), tmp_path)
    assert command[command.index("--road") + 1] == name
    manager = EnvManager(render_mode=None, config_overrides={"road": name, "vehicles_count": 5})
    try:
        first = manager.reset(seed=73)
        env = manager._env.unwrapped
        states_per_scenario = total_discrete_states(include_scenarios=False)
        assert first.discrete_state // states_per_scenario == ROAD_SCENARIOS.index(name)
        assert first.speed == pace
        assert env.vehicle.target_speed == pace
        assert env.config["reward_speed_range"] == [pace - 4, pace + 4]
        manager.step(3)
        assert env.vehicle.target_speed == pace + 2
        set_pace(env, pace, reset=True)
        manager.step(4)
        assert env.vehicle.target_speed == pace - 2
        for other in PACES.values():
            set_pace(env, other)
            manager.step(1)
            assert env.vehicle.target_speed == other
    finally:
        manager.close()


def test_mixed_schedule_balances_scenarios_and_repeats_with_seed():
    schedule = build_scenario_schedule("mixed", 8, seed=7)

    assert set(schedule) == set(PACES)
    assert max(schedule.count(name) for name in PACES) - min(
        schedule.count(name) for name in PACES
    ) <= 1
    assert schedule == build_scenario_schedule("mixed", 8, seed=7)

