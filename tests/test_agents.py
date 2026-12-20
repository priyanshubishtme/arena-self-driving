"""Tests for the project's single tabular SARSA policy."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from src.agents.sarsa import SARSAAgent
from src.data.schemas import Transition
from src.envs.state_builder import ROAD_SCENARIOS, total_discrete_states


def _transition() -> Transition:
    return Transition(
        step=0, state=[0.0] * 36, action=1, reward=0.5,
        next_state=[0.1] * 36, terminated=False, truncated=False,
        discrete_state=10, next_discrete_state=11, lane=0, speed=25.0,
    )


def test_sarsa_selects_and_updates_with_the_selected_next_action() -> None:
    agent = SARSAAgent(epsilon_start=0.0)
    agent.q_table[11, 3] = 2.0

    action = agent.act(state=None, discrete_state=10)
    assert 0 <= action < agent.num_actions

    metrics = agent.update(_transition(), next_action=3)
    assert metrics["td_error"] > 0
    assert agent.q_table[10, 1] > 0


def test_sarsa_checkpoint_round_trip() -> None:
    import shutil

    ckpt = Path("artifacts/test_checkpoints_agents")
    if ckpt.exists():
        shutil.rmtree(ckpt)
    ckpt.mkdir(parents=True, exist_ok=True)

    try:
        agent = SARSAAgent()
        agent.update(_transition(), next_action=1)
        agent.save(ckpt)

        loaded = SARSAAgent()
        loaded.load(ckpt)
        assert loaded.q_table.shape == agent.q_table.shape
        assert loaded.q_table[10, 1] == agent.q_table[10, 1]
    finally:
        shutil.rmtree(ckpt, ignore_errors=True)


def test_legacy_checkpoint_is_migrated_into_the_shared_scenario_table(tmp_path: Path) -> None:
    legacy_table = np.zeros((total_discrete_states(include_scenarios=False), 5), dtype=np.float32)
    legacy_table[10, 2] = 3.5
    np.save(tmp_path / "sarsa_q_table.npy", legacy_table)

    agent = SARSAAgent()
    agent.load(tmp_path)

    states_per_scenario = total_discrete_states(include_scenarios=False)
    assert agent.q_table.shape == (total_discrete_states(), agent.num_actions)
    for scenario_index in range(len(ROAD_SCENARIOS)):
        assert agent.q_table[scenario_index * states_per_scenario + 10, 2] == 3.5
