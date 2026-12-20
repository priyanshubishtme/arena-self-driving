"""Reproducible evaluation of raw and assisted SARSA. Does not write weights."""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from src.agents.sarsa import SARSAAgent
from src.simulation.assistance import assist
from src.simulation.env_manager import EnvManager
from src.simulation.roads import PACES
from src.simulation.traffic import maintain_viewer_traffic


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("road", choices=PACES)
    parser.add_argument("--assist", action="store_true")
    parser.add_argument("--viewer", action="store_true")
    parser.add_argument("--seed", type=int, default=120)
    parser.add_argument("--episodes", type=int, default=8)
    parser.add_argument("--steps", type=int, default=300)
    args = parser.parse_args()
    agent = SARSAAgent()
    agent.load(args.checkpoint)
    agent.set_eval_mode(True)
    random.seed(args.seed)
    np.random.seed(args.seed)
    pace = PACES[args.road]
    config = {"road": args.road, "duration": 120, "vehicles_count": 15}
    if args.viewer:
        from scripts.play_agent import tune_vehicle
        from src.simulation.traffic import configure_drive
        config.update(simulation_frequency=30, policy_frequency=15)
    manager = EnvManager(render_mode=None, config_overrides=config)
    try:
        for seed in range(args.seed, args.seed + args.episodes):
            result = manager.reset(seed=seed)
            env = manager._env.unwrapped
            if args.viewer:
                tune_vehicle(manager, pace)
                configure_drive(manager, dict(route=args.road, target_speed=pace, vehicles_count=22,
                                              vehicles_density=1., duration=120), reset=True)
                result = manager.refresh_observation()
            overrides = 0
            for _ in range(args.steps):
                proposed = agent.act(result.raw_state, result.discrete_state)
                action = assist(env, proposed) if args.assist else proposed
                overrides += int(action != proposed)
                result = manager.step(action)
                if args.viewer:
                    maintain_viewer_traffic(manager, pace)
                if result.terminated or result.truncated:
                    break
            print(json.dumps(dict(road=args.road, seed=seed, steps=manager.step_count,
                collision=bool(env.vehicle.crashed), reward=manager.total_reward,
                interventions=overrides)), flush=True)
    finally:
        manager.close()


if __name__ == "__main__":
    main()
