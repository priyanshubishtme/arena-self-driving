"""Contract tests for the local FastAPI training control surface."""

from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from backend.main import TrainingRequest, app, policy_snapshot, training_command
from src.envs.state_builder import ROAD_SCENARIOS, total_discrete_states


def test_only_sarsa_model_is_accepted() -> None:
    assert TrainingRequest().agent_type == "S"
    with pytest.raises(ValidationError):
        TrainingRequest(agent_type="legacy-model")  # type: ignore[arg-type]


def test_training_command_is_fixed_argument_vector() -> None:
    command = training_command(TrainingRequest(episodes=3, seed=7), Path("artifacts/runs/test"))
    assert command[1].endswith("scripts\\train.py") or command[1].endswith("scripts/train.py")
    assert "--episodes" in command and "3" in command
    assert "--seed" in command and "7" in command
    assert "--road" in command and command[command.index("--road") + 1] == "mixed"
    assert "shell" not in " ".join(command)


def test_policy_snapshot_exposes_scenario_sections_from_legacy_checkpoint(tmp_path, monkeypatch):
    legacy = np.zeros((total_discrete_states(include_scenarios=False), 5), dtype=np.float32)
    np.save(tmp_path / "sarsa_q_table.npy", legacy)
    monkeypatch.setattr("backend.main.checkpoints_dir", lambda: tmp_path)

    snapshot = policy_snapshot()

    assert len(snapshot["values"]) == total_discrete_states()
    assert snapshot["scenarios"] == list(ROAD_SCENARIOS)
    assert snapshot["states_per_scenario"] == total_discrete_states(include_scenarios=False)


def test_expected_routes_are_registered() -> None:
    paths = {route.path for route in app.routes}
    assert {"/", "/training/start", "/training/status/{run_id}", "/training/stop/{run_id}", "/sessions/human/start", "/sessions/agent/start", "/demonstrations/summary", "/runs", "/documentation", "/documentation/{document_id}", "/ws/training/{run_id}"} <= paths
