"""Evaluate the SARSA checkpoint and write a compact performance timeline."""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agents.sarsa import SARSAAgent
from src.simulation.env_manager import EnvManager
from scripts.train import build_scenario_schedule
from src.storage import checkpoints_dir, PROJECT_ROOT, ensure_storage_dirs
from src.training.orchestrator import TrainingOrchestrator


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=10)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--seed", type=int, default=1000)
    parser.add_argument(
        "--road",
        choices=["mixed", "city", "highway", "express", "standard"],
        default="mixed",
        help="Evaluate a balanced scenario mix or one selected scenario.",
    )
    parser.add_argument("--report", type=Path, default=PROJECT_ROOT / "accuracy.md")
    args = parser.parse_args()
    if args.episodes < 1 or args.steps < 1:
        raise SystemExit("episodes and steps must be positive")

    ensure_storage_dirs()
    agent = SARSAAgent()
    agent.load(checkpoints_dir())
    agent.set_eval_mode(True)
    orchestrator = TrainingOrchestrator(agent, checkpoint_dir=checkpoints_dir())
    env = EnvManager(render_mode=None, config_overrides={"duration": args.steps})
    results = []
    try:
        schedule = build_scenario_schedule(args.road, args.episodes, args.seed)
        for index, scenario in enumerate(schedule):
            env.set_road(scenario)
            result = orchestrator.evaluate_episode(env, seed=args.seed + index, max_steps=args.steps)
            results.append({**result, "scenario": scenario})
    finally:
        env.close()

    report = args.report
    report.parent.mkdir(parents=True, exist_ok=True)
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with report.open("a", encoding="utf-8") as handle:
        for scenario in dict.fromkeys(item["scenario"] for item in results):
            scenario_results = [item for item in results if item["scenario"] == scenario]
            rewards = [float(item["total_reward"]) for item in scenario_results]
            steps = [int(item["steps"]) for item in scenario_results]
            collision_free = sum(not item["terminated"] for item in scenario_results)
            rate = collision_free / len(scenario_results)
            handle.write(
                f"\n| {timestamp} | {scenario.title()} | {len(scenario_results)} | "
                f"{statistics.mean(rewards):.3f} | {statistics.mean(steps):.1f} | {rate:.1%} |\n"
            )
            print(
                f"{scenario.title()} ({len(scenario_results)} episodes): "
                f"average reward={statistics.mean(rewards):.3f}, "
                f"survival steps={statistics.mean(steps):.1f}, "
                f"collision-free={rate:.1%}"
            )


if __name__ == "__main__":
    main()
