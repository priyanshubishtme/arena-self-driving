"""Four-lane driving routes and two-way flow relative to the chase camera."""
from math import atan, cos, sin
from highway_env.road.lane import SineLane
from highway_env.vehicle.behavior import IDMVehicle
from src.simulation.roads import PACES, set_pace

# Lateral amplitude (m) and spatial frequency (rad/m). Highway is straight.
CURVES = {"city": (10., .034), "highway": (0., 0.), "express": (15., .012)}


def route_for(pace):
    return min(PACES, key=lambda name: abs(PACES[name]-pace))


def offset(route, x):
    amplitude, frequency = CURVES[route]
    return amplitude * sin(x*frequency)


def slope(route, x):
    amplitude, frequency = CURVES[route]
    return amplitude * frequency * cos(x*frequency)


def local_position(env, vehicle):
    x, y = vehicle.position
    return float(x), float(y-offset(getattr(env, "arena_route", "highway"), x))


def change_route(env, route):
    """Swap lane geometry while preserving every car's local lane offset."""
    previous = getattr(env, "arena_route", "highway")
    if previous == route and hasattr(env, "arena_route"):
        return
    amplitude, frequency = CURVES[route]
    start, end, _ = env.vehicle.lane_index
    lanes = env.road.network.graph[start][end]
    for i, lane in enumerate(lanes):
        lanes[i] = SineLane([0, 4*i], [1_000_000, 4*i], amplitude, frequency, 0,
                            line_types=lane.line_types, speed_limit=lane.speed_limit)
    for car in env.road.vehicles:
        x, y = local_position(env, car)
        car.position[1] = y + offset(route, x)
        car.heading += atan(slope(route, x))-atan(slope(previous, x))
        car.lane = env.road.network.get_lane(car.lane_index)
    env.arena_route = route


def place(env, car, lane_id, x, speed):
    lane_index = (*env.vehicle.lane_index[:2], lane_id)
    lane = env.road.network.get_lane(lane_index)
    car.lane_index = car.target_lane_index = lane_index
    car.lane = lane
    car.position = lane.position(x, 0)
    car.heading = lane.heading_at(x)
    car.speed = car.target_speed = speed
    car.crashed = False
    car.impact = None
    car.enable_lane_change = False


def traffic_speed(index, pace):
    # Faster traffic catches the player from behind and slower cars remain ahead.
    ratio = (1.22, .88, 1.14, .96, 1.08, .91)[index % 6]
    return max(7, min(44, pace * ratio))


def configure_drive(manager, settings, reset=False):
    env = manager._env.unwrapped
    pace = settings["target_speed"]
    route = settings.setdefault("route", route_for(pace))
    changed = getattr(env, "arena_route", None) != route
    change_route(env, route)
    # Editing the scene must preserve the speed selected by the policy.
    if reset or changed or getattr(env, "arena_pace", None) != pace:
        set_pace(env, pace, reset=reset)
        env.arena_pace = pace
    if settings.get("manual"):
        # Allow braking all the way to a stop without changing the agent's five speed levels.
        import numpy as np
        env.vehicle.target_speeds = np.arange(0., 41., 2.)
        env.vehicle.speed_index = env.vehicle.speed_to_index(pace)
    env.config["duration"] = settings["duration"]
    count, density = settings["vehicles_count"], settings["vehicles_density"]
    layout = (count, density)
    if reset or getattr(env, "arena_layout", None) != layout:
        env.arena_layout = layout
        env.config.update(vehicles_count=count, vehicles_density=density)
        ego = env.vehicle
        fleet = [car for car in env.road.vehicles if car is not ego][:count]
        while len(fleet) < count:
            fleet.append(IDMVehicle(env.road, ego.position.copy(), speed=pace))
        env.road.vehicles[:] = [ego, *fleet]
        # Stagger rows. Keep a clear pocket around the ego even at max density.
        spacing = max(17., min(45., 27./density))
        origin = float(ego.position[0])
        # Leave a passing gap on one adjacent lane instead of boxing the
        # driver in between identical pairs of cars in every lane.
        passing = ego.lane_index[2] + (1 if ego.lane_index[2] < 3 else -1)
        for i, car in enumerate(fleet):
            n = i//2
            lane = (ego.lane_index[2] + (1, 3, 2, 0)[n%4]) % 4
            distance = 18 + spacing * (n//4 + (n%4)*.23)
            if lane == passing:
                distance += spacing * (1.5 if i%2 else 2)
            x = origin + (distance if i%2 else -distance)
            place(env, car, lane, x, traffic_speed(i, pace))
        env.arena_range = max(150, 60 + spacing*((count+7)//8 + 2))
    maintain_viewer_traffic(manager, pace)


def maintain_viewer_traffic(env_manager, target_speed):
    env = env_manager._env.unwrapped
    ego = env.vehicle
    radius = getattr(env, "arena_range", 160)
    others = [car for car in env.road.vehicles if car is not ego]
    for i, car in enumerate(others):
        speed = traffic_speed(i, target_speed)
        car.target_speed = speed
        car.enable_lane_change = False
        delta = car.position[0] - ego.position[0]
        if abs(delta) <= radius and not car.crashed:
            continue
        direction = -1 if speed > ego.speed else 1
        # Never teleport into another car. If the entry is full, defer a tick.
        for row in range(3):
            x = ego.position[0] + direction * (radius - 10 - row*18)
            for j in range(4):
                lane = (i+j)%4
                if all(abs(v.position[0]-x)>16 or v.lane_index[2]!=lane
                       for v in others if v is not car):
                    place(env, car, lane, x, speed)
                    break
            else:
                continue
            break
