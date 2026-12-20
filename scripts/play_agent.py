"""Responsive native PyGame viewer for one trained autonomous agent."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame

from src.simulation.assistance import assist
from src.simulation.roads import PACES
from src.simulation.cockpit import Cockpit, setup

from src.agents.sarsa import SARSAAgent
from src.data.schemas import Transition
from src.envs.actions import action_name
from src.simulation.env_manager import EnvManager
from src.simulation.traffic import configure_drive, maintain_viewer_traffic, route_for
from src.storage import checkpoints_dir, ensure_storage_dirs


RENDER_FPS = 60
POLICY_HZ = 15
MIN_TARGET_SPEED = 8.0
MAX_TARGET_SPEED = 40.0
ROAD_MODES = (("CITY", 12.0), ("HIGHWAY", 18.0), ("EXPRESS", 24.0))


def road_mode_name(speed: float) -> str:
    return min(ROAD_MODES, key=lambda mode: abs(mode[1] - speed))[0]


def cycle_road_mode(settings: dict) -> None:
    routes = list(PACES)
    old = settings.get("route", route_for(settings["target_speed"]))
    route = routes[(routes.index(old)+1)%len(routes)]
    settings.update(route=route, target_speed=PACES[route])



def tune_vehicle(env_mgr: EnvManager, target_speed: float) -> None:
    env = env_mgr._env.unwrapped
    for driver in getattr(env, "controlled_vehicles", []):
        driver.color = (255, 166, 77)
        driver.LENGTH, driver.WIDTH = 6.5, 2.6
        driver.speed, driver.target_speed = target_speed, target_speed


def main() -> None:
    parser = argparse.ArgumentParser(description="Responsive native viewer for the SARSA policy")
    parser.add_argument("--vehicles-count", type=int, default=22)
    parser.add_argument("--duration", type=int, default=120, help="Episode duration in real-time seconds")
    parser.add_argument("--vehicles-density", type=float, default=1.0)
    parser.add_argument("--target-speed", type=float, default=18.0)
    parser.add_argument("--road", choices=tuple(PACES), default=None)
    parser.add_argument("--train", action="store_true", help="Train while viewing")
    parser.add_argument("--save", action="store_true", help="Save checkpoint on exit")
    parser.add_argument("--raw", action="store_true", help="Disable the proximity checks during playback")
    args = parser.parse_args()
    target_speed = PACES[args.road] if args.road else args.target_speed
    settings = {"vehicles_count": args.vehicles_count, "vehicles_density": args.vehicles_density,
                "duration": args.duration, "target_speed": target_speed}

    settings.update(route=args.road or route_for(target_speed), rate=1.0)
    pygame.init()
    view = Cockpit()
    settings["assist"] = not args.raw
    mode = "Live training" if args.train else ("Raw SARSA" if args.raw else "Assisted drive")
    if not setup(view, settings, mode, cycle_road_mode, road_mode_name, spectator=not args.train):
        pygame.quit()
        return

    agent = SARSAAgent()
    ensure_storage_dirs()
    checkpoint_dir = checkpoints_dir()
    try:
        agent.load(checkpoint_dir)
        print("SARSA checkpoint loaded.")
    except Exception as error:
        print(f"No SARSA checkpoint found ({error}). Agent will act randomly.")
    agent.set_eval_mode(not args.train)

    env_mgr = EnvManager(render_mode=None, config_overrides={
        "road": settings["route"],
        "vehicles_count": settings["vehicles_count"], "vehicles_density": settings["vehicles_density"],
        "duration": settings["duration"], "simulation_frequency": 30, "policy_frequency": POLICY_HZ,
        "screen_height": 390,
    })
    result = env_mgr.reset()
    tune_vehicle(env_mgr, settings["target_speed"])
    env = env_mgr._env.unwrapped
    configure_drive(env_mgr, settings, reset=True)
    view.route = settings["route"]
    view.capture(env)
    result = env_mgr.refresh_observation()
    clock = pygame.time.Clock()
    paused, show_hud, elapsed = False, True, 0.0
    action, updates, loss_total = 1, 0, 0.0
    pending = None
    button_bounds = view.buttons

    def edit_settings():
        nonlocal result, pending
        if setup(view, settings, mode, cycle_road_mode, road_mode_name, live=True, spectator=not args.train):
            env_mgr.set_road(settings["route"])
            configure_drive(env_mgr, settings)
            view.route = settings["route"]
            view.current = None
            view.capture(env)
            result = env_mgr.refresh_observation()
            pending = None
        clock.tick()


    def set_target_speed(delta: float = 0.0, cycle: bool = False) -> None:
        nonlocal result, pending
        if cycle:
            cycle_road_mode(settings)
        else:
            settings["target_speed"] = min(MAX_TARGET_SPEED, max(MIN_TARGET_SPEED, settings["target_speed"] + delta))
            settings["route"] = route_for(settings["target_speed"])
        env_mgr.set_road(settings["route"])
        configure_drive(env_mgr, settings)
        view.route = settings["route"]
        result = env_mgr.refresh_observation()
        pending = None
        view.capture(env)

    def set_duration(delta: int) -> None:
        settings["duration"] = min(3600, max(10, settings["duration"] + delta))
        env_mgr._env.unwrapped.config["duration"] = settings["duration"]

    def set_epsilon(delta: float) -> None:
        if args.train:
            agent.epsilon = min(1.0, max(agent.epsilon_end, agent.epsilon + delta))

    try:
        while not (result.terminated or result.truncated):
            frame_seconds = min(clock.tick(RENDER_FPS), 150) / 1000.0
            for event in pygame.event.get():
                if ((event.type == pygame.KEYDOWN and event.key == pygame.K_TAB) or
                    (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and
                     button_bounds.get("settings", pygame.Rect(0,0,0,0)).collidepoint(event.pos))):
                    edit_settings()
                    continue
                if not args.train:
                    if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                        raise KeyboardInterrupt
                    continue
                if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                    view.show_radar = not view.show_radar
                    continue
                if event.type == pygame.QUIT:
                    raise KeyboardInterrupt
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        raise KeyboardInterrupt
                    if event.key in (pygame.K_UP,pygame.K_DOWN):
                        set_target_speed(1 if event.key == pygame.K_UP else -1)
                    elif event.key in (pygame.K_p, pygame.K_SPACE):
                        paused, elapsed = not paused, 0.0
                    elif event.key == pygame.K_h:
                        show_hud = not show_hud
                        view.show_radar = show_hud
                    elif event.key == pygame.K_n:
                        view.night = not view.night
                    elif event.key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                        set_target_speed(1.0)
                    elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                        set_target_speed(-1.0)
                    elif event.key == pygame.K_LEFTBRACKET:
                        set_duration(-10)
                    elif event.key == pygame.K_RIGHTBRACKET:
                        set_duration(10)
                    elif event.key in (pygame.K_SLASH, pygame.K_m):
                        set_target_speed(cycle=True)
                    elif event.key == pygame.K_q:
                        set_epsilon(-0.05)
                    elif event.key == pygame.K_e:
                        set_epsilon(0.05)
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if button_bounds.get("pause", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        paused, elapsed = not paused, 0.0
                    elif button_bounds.get("slower", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        set_target_speed(-1.0)
                    elif button_bounds.get("faster", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        set_target_speed(1.0)
                    elif button_bounds.get("shorter", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        set_duration(-10)
                    elif button_bounds.get("longer", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        set_duration(10)
                    elif button_bounds.get("mode", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        set_target_speed(cycle=True)
                    elif button_bounds.get("epsilon_down", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        set_epsilon(-0.05)
                    elif button_bounds.get("epsilon_up", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        set_epsilon(0.05)
            if not paused:
                elapsed += frame_seconds * settings["rate"]
                while elapsed >= 1 / POLICY_HZ and not (result.terminated or result.truncated):
                    action = pending if pending is not None else agent.act(result.raw_state, result.discrete_state)
                    proposed = action
                    if not args.train and settings["assist"]:
                        action = assist(env, proposed)
                    view.assisted = action != proposed
                    previous = result
                    result = env_mgr.step(action)
                    maintain_viewer_traffic(env_mgr, settings["target_speed"])
                    view.capture(env)
                    if args.train:
                        pending = None if result.terminated or result.truncated else agent.act(
                            result.raw_state, result.discrete_state)
                        metrics = agent.update(Transition(step=env_mgr.step_count - 1, state=previous.raw_state.tolist(), action=action, reward=result.reward, next_state=result.raw_state.tolist(), terminated=result.terminated, truncated=result.truncated, discrete_state=previous.discrete_state, next_discrete_state=result.discrete_state, lane=result.lane_index, speed=result.speed), next_action=pending)
                        if metrics:
                            updates += 1
                            loss_total += float(metrics.get("loss", metrics.get("td_error", 0.0)))
                    elapsed -= 1 / POLICY_HZ
            view.world(1 if paused or result.terminated or result.truncated else elapsed * POLICY_HZ)
            view.hud("TRAIN" if args.train else "SARSA", settings, result, env_mgr.step_count,
                     env_mgr.total_reward, action_name(action), paused, show_hud,
                     agent.epsilon if args.train else None)
            pygame.display.flip()
        print(f"Episode ended after {env_mgr.step_count} steps; reward={env_mgr.total_reward:.2f}.")
        if args.train and updates:
            print(f"Training updates={updates}; average loss/TD={loss_total / updates:.4f}")
        finished = True
        while finished:
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    finished = False
            view.overlay("Collision" if result.terminated else "Replay complete", "Esc   Close replay")
            pygame.display.flip()
            clock.tick(RENDER_FPS)
    except KeyboardInterrupt:
        print("Stopped by user.")
    finally:
        env_mgr.close()
        pygame.quit()
        if args.save:
            agent.save(checkpoint_dir)
            print("Checkpoint saved.")


if __name__ == "__main__":
    main()
