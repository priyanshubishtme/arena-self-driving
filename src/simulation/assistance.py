"""Independent proximity checks for the simulator's assisted playback mode."""

from src.envs.actions import Action
from src.simulation.traffic import local_position


def assist(env, proposed: int) -> int:
    """Veto occupied merges and slow down while approaching slower traffic.

    This layer uses simulator vehicle positions, independently of the Q-table.
    Lane centres in this four-lane HighwayEnv scene are four metres apart.
    """
    ego = env.vehicle
    x, y = local_position(env, ego)
    lane = ego.target_lane_index[2]
    changing = abs(y - lane * 4) > .35
    shift = {Action.LANE_LEFT: -1, Action.LANE_RIGHT: 1}.get(proposed, 0)
    destination = lane + shift
    available = {} if changing else {
        index: float("inf") for index in (lane-1, lane+1)
        if 0 <= index < env.config["lanes_count"]
    }
    lead_gap = float("inf")
    lead_speed = None
    brake = False
    hold = False
    for car in env.road.vehicles:
        if car is ego:
            continue
        dx = car.position[0] - x
        _, lateral = local_position(env, car)
        closing = ego.speed - car.speed
        clearance = abs(dx) - (car.LENGTH + ego.LENGTH) / 2
        # Check both the present and intended lane of merging traffic.
        other = getattr(car, "target_lane_index", None)
        intent = other[2] * 4 if other else lateral
        for index in tuple(available):
            if min(abs(lateral-4*index), abs(intent-4*index)) >= 2.6:
                continue
            approach = max(0, closing if dx > 0 else -closing)
            if clearance < 10 + .65 * ego.speed + 3 * approach:
                del available[index]
            elif dx > 0:
                available[index] = min(available[index], clearance)
        if dx <= 0 or min(abs(lateral-y), abs(lateral-4*lane), abs(intent-4*lane)) >= 2.35:
            continue
        if clearance < lead_gap:
            lead_gap, lead_speed = clearance, car.speed
        buffer = max(7, ego.speed * 1.05)
        brake |= clearance < buffer + 3 * max(0, closing)
        hold |= clearance < buffer * 1.6 + 4 * max(0, closing)
    # Only viewer sessions have a route pace. Prefer a clear passing lane
    # when the policy repeatedly slows behind a slower vehicle.
    pace = getattr(env, "arena_pace", None)
    now = getattr(env, "time", 0.)
    ready = now >= getattr(env, "arena_next_merge", 0.)
    if shift and ready and destination in available:
        if pace is not None:
            env.arena_next_merge = now + 4.
        return proposed
    if (pace is not None and ready and available and lead_speed is not None
            and lead_speed < .95 * pace and lead_gap < max(34., 2.3 * pace)
            and lead_gap > max(9., ego.speed * .8)):
        best = max(available, key=available.get)
        if available[best] > lead_gap + 10:
            env.arena_next_merge = now + 4.
            return int(Action.LANE_LEFT if best < lane else Action.LANE_RIGHT)
    # The five policy speeds bottom out at pace - 4. In a slower queue,
    # IDLE preserves a lower following target without changing the action grid.
    if (pace is not None and brake and ego.speed <= pace - 3
            and lead_speed < pace - 4 and hasattr(ego, "target_speed")):
        ego.target_speed = max(0., lead_speed + min(0., (lead_gap - buffer) * .35))
        return int(Action.IDLE)
    if brake:
        return int(Action.SLOWER)
    if shift or (hold and proposed == Action.FASTER):
        return int(Action.IDLE)
    return proposed
