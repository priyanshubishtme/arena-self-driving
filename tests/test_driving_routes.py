"""Exercise the same physics and live settings used by both desktop sessions."""
import pytest
from src.simulation.env_manager import EnvManager
from src.simulation.roads import PACES
from src.simulation.traffic import configure_drive, local_position, offset


@pytest.fixture
def manager():
    mgr = EnvManager(render_mode=None, config_overrides={"vehicles_count": 15,
                      "simulation_frequency":30, "policy_frequency":15})
    mgr.reset(seed=510)
    yield mgr
    mgr.close()


@pytest.mark.parametrize("name", list(PACES))
def test_route_geometry_and_approaching_traffic(manager, name):
    env = manager._env.unwrapped
    config = dict(route=name, target_speed=PACES[name], vehicles_count=22,
                  vehicles_density=1, duration=120)
    configure_drive(manager,config,reset=True)
    lane = env.road.network.get_lane(env.vehicle.lane_index)
    for x in (27,86,149):
        assert lane.position(x,0)[1] == pytest.approx(4*env.vehicle.lane_index[2]+offset(name,x))
    assert bool(abs(lane.heading_at(25))>.01) == (name!="highway")
    assert len(env.road.vehicles)==23
    assert any(v.position[0]<env.vehicle.position[0] and v.speed>env.vehicle.speed
               for v in env.road.vehicles)
    for _ in range(6):
        result=manager.step(1)
        assert not result.terminated
    assert env.vehicle.on_road


def test_route_switch_and_manual_brake_range(manager):
    env=manager._env.unwrapped
    settings=dict(route="city",target_speed=12,vehicles_count=8,
                  vehicles_density=1,duration=40,manual=True)
    configure_drive(manager,settings,reset=True)
    before=local_position(env,env.vehicle)
    settings.update(route="express",vehicles_count=28,target_speed=24,duration=90)
    configure_drive(manager,settings)
    assert local_position(env,env.vehicle)==pytest.approx(before)
    assert env.vehicle.target_speeds[0]==0
    assert len(env.road.vehicles)==29
    assert env.config["duration"]==90
    assert env.vehicle.target_speed==24



@pytest.mark.parametrize("name", list(PACES))
def test_viewer_completes_assisted_lane_change(manager, name):
    from src.simulation.assistance import assist
    from src.envs.actions import Action

    env = manager._env.unwrapped
    settings = dict(route=name, target_speed=PACES[name], vehicles_count=22,
                    vehicles_density=1., duration=120)
    configure_drive(manager, settings, reset=True)
    start = env.vehicle.lane_index[2]
    for step in range(45):
        result = manager.step(assist(env, Action.SLOWER))
        assert not result.terminated
        if result.lane_index != start:
            assert abs(result.lane_index - start) == 1
            return
    pytest.fail("No lane boundary crossed")
