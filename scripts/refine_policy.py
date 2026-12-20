"""Fine-tune a separate SARSA checkpoint on alternating highway and express traffic."""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.agents.sarsa import SARSAAgent
from src.simulation.env_manager import EnvManager
from src.training.orchestrator import TrainingOrchestrator


class TrafficPractice(EnvManager):
    """Use shaped rewards only for practice. Evaluation uses the standard environment."""
    def step(self, action):
        result = super().step(action)
        env = self._env.unwrapped
        ego = env.vehicle
        penalty = .12 if action in (0, 2) else 0
        for car in env.road.vehicles:
            if car is ego:
                continue
            dx, dy = car.position - ego.position
            if dx > 0 and abs(dy) < 2.4:
                margin = 6 + ego.speed * 1.2 + max(0, ego.speed-car.speed) * 2
                penalty += 2 * max(0, 1 - dx/margin)
        result.reward -= 35 if result.terminated else penalty
        return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--episodes", type=int, default=48)
    parser.add_argument("--conservative", action="store_true",
                        help="Lower the step size and exploration rate to preserve learned behaviours.")
    args = parser.parse_args()
    if args.source.resolve() == args.destination.resolve():
        parser.error("Use a separate destination for the candidate.")
    random.seed(5400)
    agent = SARSAAgent(lr=.16, gamma=.97, epsilon_start=.16, epsilon_end=.035, epsilon_decay=.9996)
    if args.conservative:
        agent = SARSAAgent(lr=.018, gamma=.99, epsilon_start=.07, epsilon_end=.012, epsilon_decay=.9995)
    agent.load(args.source)
    trainer = TrainingOrchestrator(sarsa_agent=agent, checkpoint_dir=args.destination)
    args.destination.mkdir(parents=True, exist_ok=True)
    with (args.destination/"practice.jsonl").open("w") as stream:
        for i in range(args.episodes):
            road = ("highway","express")[i%2]
            env = TrafficPractice(render_mode=None, config_overrides={
                "road":road, "simulation_frequency":5, "policy_frequency":5,
                "vehicles_count":15, "duration":60, "vehicles_density":1+.1*((i//2)%3)})
            try:
                result = trainer.train_episode(env, seed=5400+i, max_steps=240)
                result.update(road=road, seed=5400+i)
                print(json.dumps(result), file=stream, flush=True)
                if (i+1)%8 == 0:
                    agent.save(args.destination)
                    print("Completed",i+1,flush=True)
            finally:
                env.close()
    agent.save(args.destination)


if __name__ == "__main__":
    main()
