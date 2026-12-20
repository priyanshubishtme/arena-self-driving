"""Native PyGame human-driving recorder with responsive held-key controls."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame

from src.simulation.roads import PACES
from src.simulation.cockpit import Cockpit, setup

from src.envs.actions import Action, action_name
from src.human.control_bindings import active_actions, load_control_profiles
from src.human.episode_manager import EpisodeManager
from src.simulation.traffic import configure_drive, maintain_viewer_traffic, route_for


RENDER_FPS = 60
DECISION_HZ = 15
MIN_TARGET_SPEED = 8.0
MAX_TARGET_SPEED = 40.0
ROAD_MODES = (("CITY", 12.0), ("HIGHWAY", 18.0), ("EXPRESS", 24.0))
PYGAME_KEYS = {
    "left": pygame.K_LEFT, "right": pygame.K_RIGHT,
    "up": pygame.K_UP, "down": pygame.K_DOWN,
    "space": pygame.K_SPACE,
}


def profile_summary(profile: dict[Action, tuple[str, ...]]) -> str:
    def keys(action: Action) -> str:
        return "/".join(key.upper() for key in profile[action]) or "-"
    return f"{keys(Action.FASTER)} accelerate   {keys(Action.SLOWER)} brake   {keys(Action.LANE_LEFT)}/{keys(Action.LANE_RIGHT)} lanes"


def cycle_road_mode(settings: dict) -> str:
    """Select the next realistic target-speed preset."""
    routes = list(PACES)
    old = settings.get("route", route_for(settings["target_speed"]))
    route = routes[(routes.index(old)+1)%len(routes)]
    settings.update(manual=True, route=route, target_speed=PACES[route])
    return route.upper()


def road_mode_name(speed: float) -> str:
    return min(ROAD_MODES, key=lambda mode: abs(mode[1] - speed))[0]


def make_driver_visible(mgr: EpisodeManager, vehicle: str, target_speed: float) -> None:
    """Give the human vehicle an unmistakable colour and a modest size boost."""
    env = mgr._env_mgr._env.unwrapped
    for driver in getattr(env, "controlled_vehicles", []):
        driver.color = (255, 166, 77)
        driver.LENGTH = 6.5
        driver.WIDTH = 2.6
        driver.speed = target_speed
        driver.target_speed = target_speed


def main() -> None:
    parser = argparse.ArgumentParser(description="Responsive native PyGame human-training recorder")
    parser.add_argument("--vehicles-count", type=int, default=22, help="NPC vehicles (default: 22)")
    parser.add_argument("--duration", type=int, default=120, help="Episode duration in real-time seconds (default: 120)")
    parser.add_argument("--vehicles-density", type=float, default=1.0, help="Traffic density multiplier (default: 1.0)")
    parser.add_argument("--target-speed", type=float, default=18.0, help="Initial speed in m/s (default: 18.0)")
    parser.add_argument("--road", choices=tuple(PACES), default=None)
    args = parser.parse_args()
    # One-policy application: demonstrations are always for SARSA.
    args.vehicle = "S"

    target_speed = PACES[args.road] if args.road else args.target_speed
    settings = {"vehicles_count": args.vehicles_count, "vehicles_density": args.vehicles_density,
                "duration": args.duration, "target_speed": target_speed}
    default_profile, profiles = load_control_profiles()

    settings.update(manual=True, route=args.road or route_for(target_speed), rate=1.0)
    pygame.init()
    view = Cockpit()
    mode = "Manual drive"
    if not setup(view, settings, mode, cycle_road_mode, road_mode_name):
        pygame.quit()
        return

    config = {
        "road": settings["route"],
        "vehicles_count": settings["vehicles_count"], "vehicles_density": settings["vehicles_density"],
        "duration": settings["duration"], "initial_speed": settings["target_speed"],
        "simulation_frequency": 30, "policy_frequency": DECISION_HZ, "screen_height": 390,
    }
    mgr = EpisodeManager(render_mode=None, max_steps=settings["duration"] * DECISION_HZ)
    result = mgr.start(vehicle=args.vehicle, config_overrides=config)
    make_driver_visible(mgr, args.vehicle, settings["target_speed"])
    env = mgr._env_mgr._env.unwrapped
    configure_drive(mgr._env_mgr, settings, reset=True)
    view.route = settings["route"]
    view.capture(env)
    result = mgr._env_mgr.refresh_observation()
    clock = pygame.time.Clock()
    mgr._prev_result = result
    show_hud, paused = True, False
    decision_elapsed = 0.0
    last_applied = Action.IDLE
    pending = None
    button_bounds = view.buttons

    def edit_settings():
        nonlocal result, pending
        if setup(view, settings, mode, cycle_road_mode, road_mode_name, live=True):
            mgr._env_mgr.set_road(settings["route"])
            configure_drive(mgr._env_mgr, settings)
            view.route = settings["route"]
            view.current = None
            view.capture(env)
            result = mgr._env_mgr.refresh_observation()
            pending = None
            mgr._prev_result = result
            mgr.set_max_steps(settings["duration"] * DECISION_HZ)
        clock.tick()


    def adjust_target_speed(delta: float) -> None:
        settings["target_speed"] = min(MAX_TARGET_SPEED, max(MIN_TARGET_SPEED, settings["target_speed"] + delta))
        apply_road_mode()

    def apply_road_mode() -> None:
        nonlocal result, pending
        mgr._env_mgr.set_road(settings["route"])
        configure_drive(mgr._env_mgr, settings)
        view.route = settings["route"]
        result = mgr._env_mgr.refresh_observation()
        mgr._prev_result = result
        pending = None
        view.capture(env)

    def adjust_duration(delta: int) -> None:
        settings["duration"] = min(3600, max(10, settings["duration"] + delta))
        env.config["duration"] = settings["duration"]
        mgr.set_max_steps(settings["duration"] * DECISION_HZ)

    try:
        while not mgr.is_done:
            elapsed = min(clock.tick(RENDER_FPS), 150) / 1000.0
            for event in pygame.event.get():
                if ((event.type == pygame.KEYDOWN and event.key == pygame.K_TAB) or
                    (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and
                     button_bounds.get("settings", pygame.Rect(0,0,0,0)).collidepoint(event.pos))):
                    edit_settings()
                    continue
                if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                    view.show_radar = not view.show_radar
                    continue
                if event.type == pygame.QUIT:
                    mgr.discard()
                    return
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        mgr.discard()
                        return
                    if not paused and event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
                        lane = env.road.network.get_lane(env.vehicle.target_lane_index)
                        if abs(lane.local_coordinates(env.vehicle.position)[1]) < .8:
                            pending = Action.LANE_LEFT if event.key in (pygame.K_LEFT,pygame.K_a) else Action.LANE_RIGHT
                    # A simultaneous throttle key must not erase a queued lane tap.
                    if (not paused and pending not in (Action.LANE_LEFT, Action.LANE_RIGHT)
                            and event.key in (pygame.K_UP, pygame.K_DOWN, pygame.K_w, pygame.K_s)):
                        pending = Action.FASTER if event.key in (pygame.K_UP, pygame.K_w) else Action.SLOWER
                    if event.key in (pygame.K_p, pygame.K_SPACE):
                        paused = not paused
                        decision_elapsed = 0.0
                    elif event.key == pygame.K_h:
                        show_hud = not show_hud
                        view.show_radar = show_hud
                    elif event.key == pygame.K_n:
                        view.night = not view.night
                    elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                        adjust_target_speed(-1.0)
                    elif event.key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                        adjust_target_speed(1.0)
                    elif event.key == pygame.K_LEFTBRACKET:
                        adjust_duration(-10)
                    elif event.key == pygame.K_RIGHTBRACKET:
                        adjust_duration(10)
                    elif event.key in (pygame.K_SLASH, pygame.K_m):
                        cycle_road_mode(settings)
                        apply_road_mode()
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if button_bounds.get("pause", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        paused = not paused
                        decision_elapsed = 0.0
                    elif button_bounds.get("slower", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        adjust_target_speed(-1.0)
                    elif button_bounds.get("faster", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        adjust_target_speed(1.0)
                    elif button_bounds.get("shorter", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        adjust_duration(-10)
                    elif button_bounds.get("longer", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        adjust_duration(10)
                    elif button_bounds.get("mode", pygame.Rect(0, 0, 0, 0)).collidepoint(event.pos):
                        cycle_road_mode(settings)
                        apply_road_mode()

            keys = pygame.key.get_pressed()
            pressed = {name for name, keycode in PYGAME_KEYS.items() if keys[keycode]}
            if keys[pygame.K_w]:
                pressed.add("up")
            if keys[pygame.K_s]:
                pressed.add("down")
            held = active_actions(profiles[default_profile], pressed)
            if not paused:
                decision_elapsed += elapsed * settings["rate"]
                while decision_elapsed >= 1 / DECISION_HZ and not mgr.is_done:
                    action = pending if pending is not None else next(
                        (a for a in held if a in (Action.FASTER, Action.SLOWER)), Action.IDLE)
                    pending = None
                    result = mgr.act_action(action)
                    maintain_viewer_traffic(mgr._env_mgr, settings["target_speed"])
                    view.capture(env)
                    last_applied = action
                    decision_elapsed -= 1 / DECISION_HZ
            view.world(1 if paused or mgr.is_done else decision_elapsed * DECISION_HZ)
            view.hud("MANUAL", settings, result, mgr.step_count, mgr.total_reward,
                     action_name(last_applied), paused, show_hud)
            pygame.display.flip()

        while mgr.is_active:
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    mgr.discard()
                    return
                if event.type == pygame.KEYDOWN and event.key == pygame.K_s:
                    path = mgr.save()
                    print(f"Saved demonstration: {path}")
                    return
                if event.type == pygame.KEYDOWN and event.key == pygame.K_x:
                    mgr.discard()
                    print("Episode discarded.")
                    return
            view.overlay("Collision" if result.terminated else "Drive complete",
                         "S   Save demonstration       X   Discard")
            pygame.display.flip()
            clock.tick(RENDER_FPS)
    except KeyboardInterrupt:
        if mgr.is_active:
            mgr.discard()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
