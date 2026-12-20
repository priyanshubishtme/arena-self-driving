"""Regression tests for display interpolation and policy inspection."""
import numpy as np
import pytest
from fastapi import HTTPException

from backend import main
from src.envs.state_builder import ROAD_SCENARIOS, total_discrete_states
from src.simulation.cockpit import mix_pos


def test_display_interpolation_skips_recycled_traffic():
    assert mix_pos((1, 2), (3, 6), .5) == (2, 4)
    assert mix_pos((-150, 2), (92, 2), .5) == (92, 2)


def test_policy_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "checkpoints_dir", lambda: tmp_path)
    path = tmp_path / "sarsa_q_table.npy"
    np.save(path, np.zeros((864, 5)))
    snapshot = main.policy_snapshot()
    assert len(snapshot["values"]) == total_discrete_states()
    assert snapshot["actions"] == ["Left", "Idle", "Right", "Faster", "Slower"]
    assert snapshot["scenarios"] == list(ROAD_SCENARIOS)
    np.save(path, np.zeros((1, 5)))
    with pytest.raises(HTTPException) as error:
        main.policy_snapshot()
    assert error.value.status_code == 503
