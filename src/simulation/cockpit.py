"""Perspective renderer for the four-lane HighwayEnv world.

Distances are metres. Project each road marking and vehicle into a chase
camera. Only the interpolated display positions live here, never physics.
"""
from functools import lru_cache
from src.simulation.scenery import Fleet, asphalt, backdrops, light

import pygame as pg
from src.simulation.roads import PACES
from src.simulation.routes import draw_route
from src.simulation.traffic import local_position

W, H = 1080, 648
SKYLINE = 190
ICE = (238, 246, 255)
MUTED = (159, 178, 206)
MINT = (96, 248, 203)
INK = (18, 18, 20)
GOLD = (255, 180, 69)
CARS = [(108, 160, 246), (211, 220, 241), (184, 136, 234), (63, 191, 184)]


@lru_cache(20)
def font(size, bold):
    return pg.font.SysFont("segoeui", size, bold)


def label(screen, text, x, y, size=16, color=ICE, bold=False, center=False):
    img = font(size, bold).render(str(text), True, color)
    screen.blit(img, img.get_rect(center=(x, y)) if center else (x, y))


def box(screen, rect, color=INK, radius=10):
    return pg.draw.rect(screen, color, rect, border_radius=radius)


class Cockpit:
    def __init__(self):
        font.cache_clear()
        self.screen = pg.display.set_mode((W, H))
        pg.display.set_caption("ARENA   /   Highway Lab")
        self.skies = backdrops(W, H, SKYLINE)
        self.pavement = [asphalt(W, H-SKYLINE, night) for night in (False, True)]
        self.fleet = Fleet()
        self.route = "highway"
        self._layer = pg.Surface((W,H)).convert()
        self._layer.set_colorkey((255,0,255))
        self.night = True
        self.show_radar = True
        self.lane_message = None
        self.gap = None
        self.assisted = False
        self.old = self.current = None
        self.buttons = {}
        self.car_style = 0

    def capture(self, env):
        ego = env.vehicle
        self.old = self.current
        self.current = {v: local_position(env, v) for v in env.road.vehicles}
        self.ego = ego
        # Ease the chase camera at the fixed simulation rate, independent of FPS.
        lateral = self.current[ego][1]
        # A lane request lasts one decision. Display it until the car settles.
        target = ego.target_lane_index[2]
        error = target * 4 - lateral
        self.lane_message = None
        if abs(error) > .55:
            direction = "right" if error > 0 else "left"
            self.lane_message = f"Moving {direction} to lane {target + 1}"
        self.previous_camera = self.camera if self.old else lateral
        self.camera = self.previous_camera + .34 * (lateral - self.previous_camera)
        # Bumper clearance to the nearest vehicle centred in our lane.
        x, y = self.current[ego]
        self.gap = min((max(0, a-x-(ego.LENGTH+car.LENGTH)/2)
                        for car,(a,b) in self.current.items() if a>x and abs(b-y)<2), default=None)

    def world(self, fraction):
        t = min(1, max(0, fraction))
        cars = {v: mix_pos((self.old or {}).get(v, pos), pos, t)
                for v, pos in self.current.items()}
        x, y = cars[self.ego]
        self.road(x, y, [(a-x, b, GOLD if v is self.ego else CARS[i % 4])
                         for i, (v, (a,b)) in enumerate(cars.items())],
                  self.previous_camera + (self.camera - self.previous_camera) * t)
        # Map also shows traffic approaching from behind.
        s = self.screen
        if not self.show_radar:
            return
        box(s, (932, 22, 124, 202))
        pg.draw.line(s,(79,90,110),(946,154),(1042,154))
        label(s, "RADAR", 994, 40, 13, MINT, True, True)
        for i in range(5):
            pg.draw.line(s, (52, 66, 93), (946+i*24, 58), (946+i*24, 210))
        for v, (a, b) in cars.items():
            if -38 < a-x < 65:
                box(s, (953 + b*6, 146 - (a-x)*1.38, 10, 17), GOLD if v is self.ego else (MINT if a < x and v.speed > self.ego.speed else ICE), 3)

    def road(self, distance, lateral, vehicles, camera=None):
        s = self.screen
        project = draw_route(self, distance, lateral, camera)
        for z, side, color in sorted(vehicles, reverse=True):
            if -4 < z < 210:
                model = self.car_style if color == GOLD else 1+CARS.index(color)%3
                self.fleet.draw(s, project, side, z, model)

    def hud(self, mode, settings, result, steps, reward, action, paused, show, epsilon=None):
        self.buttons.clear()
        s = self.screen
        if show:
            spectator = mode == "SARSA"
            box(s,(24,22,246,80))
            label(s, f"{self.route.upper()}    /    {mode}",40,33,15,GOLD,True)
            maneuver = {"LEFT":"Changing left","RIGHT":"Changing right","IDLE":"Cruising",
                        "SLOWER":"Slowing down","FASTER":"Accelerating"}
            label(s, self.lane_message or maneuver.get(action.upper().removeprefix("LANE_"),action.replace("_"," ").title()),40,58,20,ICE,True)
            if self.assisted:
                box(s,(24,110,246,36))
                label(s, "Proximity assist active",40,116,16,MINT,True)
            top = 542 if spectator else 490
            box(s,(0,top,W,648-top),INK,0)
            seconds = steps / 15
            duration = settings["duration"]
            box(s,(0,top,int(W*min(1,seconds/duration)),3),GOLD,0)
            gap = "Clear" if self.gap is None else f"{self.gap:.1f} m"
            near = self.gap is not None and self.gap < result.speed
            remaining = max(0, duration - int(seconds))
            fields = [("Speed",f"{result.speed*3.6:.0f} km/h"), ("Lane",f"{result.lane_index+1} of 4"),
                      ("Car ahead",gap),("Total reward",f"{reward:+.1f}"),
                      ("Time left",f"{remaining//60}:{remaining%60:02d}")]
            for i,(title,value) in enumerate(fields):
                left = 32 + i*210
                if i:
                    pg.draw.line(s,(48,54,66),(left-24,top+23),(left-24,top+77))
                label(s,title,left,top+14,17,MUTED,True)
                tint = (255,120,108) if i==2 and near else GOLD if i==0 else ICE
                label(s,value,left,top+39,27,tint,True)
            if spectator:
                rect = pg.Rect(955,top+29,111,43)
                box(s,rect,GOLD if rect.collidepoint(pg.mouse.get_pos()) else (44,52,62),10)
                label(s,"Settings",*rect.center,16,INK if rect.collidepoint(pg.mouse.get_pos()) else ICE,True,True)
                self.buttons["settings"] = rect
            else:
                controls = [("pause","Resume" if paused else "Pause"),("slower","- Speed"),("faster","+ Speed"),
                            ("shorter","- 10 s"),("longer","+ 10 s"),("mode",self.route.title()),("settings","Settings")]
                if epsilon is not None:
                    controls += [("epsilon_down","Q  - ε"),("epsilon_up","E  + ε")]
                width = 110 if epsilon is not None else 124
                for i,(key,text) in enumerate(controls):
                    rect = pg.Rect(26+width*i,584,width-9,44)
                    active = key=="settings"
                    box(s,rect,GOLD if active else (56,64,77) if rect.collidepoint(pg.mouse.get_pos()) else (34,40,50),10)
                    label(s,text,*rect.center,16,INK if active else ICE,True,True)
                    self.buttons[key] = rect
                if epsilon is None:
                    label(s,f"{settings.get('rate',1):g}x playback",911,595,16,MUTED)
        if paused:
            self.overlay("Paused", "P   Resume drive")

    def overlay(self, title, subtitle):
        box(self.screen,(285,212,510,130))
        label(self.screen,title,540,254,32,ICE,True,True)
        label(self.screen,subtitle,540,302,18,MINT,True,True)


def mix_pos(old, new, t):
    if abs(old[0]-new[0]) > 10:
        return new
    return tuple(x+(y-x)*t for x,y in zip(old,new))


def setup(view, settings, mode, cycle, preset, live=False, spectator=False):
    """Edit a copy. Only Apply changes the active simulation."""
    screen = view.screen
    clock = pg.time.Clock()
    draft = dict(settings)
    draft.setdefault("route", preset(settings["target_speed"]).lower())
    draft.setdefault("rate", 1.)
    original = (view.route, view.night, view.show_radar, view.car_style)
    items = [
        ("vehicles_count","Traffic",1,4,60,pg.K_DOWN,pg.K_UP),
        ("vehicles_density","Density",.1,.2,3,pg.K_LEFT,pg.K_RIGHT),
        ("target_speed","Pace · m/s",1,8,40,pg.K_MINUS,pg.K_EQUALS),
        ("duration","Length · sec",10,10,3600,pg.K_LEFTBRACKET,pg.K_RIGHTBRACKET),
        ("rate","Playback",.25,.25,2,pg.K_COMMA,pg.K_PERIOD),
    ]
    if spectator:
        items = [row for row in items if row[0] != "target_speed"]
    distance = 0.
    while True:
        view.route = draft["route"]
        distance += clock.tick(30)*.001*draft["target_speed"]*draft["rate"]
        view.road(distance,8,[(0,8,GOLD),(23,4,CARS[0]),(41,12,CARS[1])])
        box(screen,(20,18,398,606))
        buttons = {}
        def button(key, text, x, y, width, active=False):
            rect = pg.Rect(x,y,width,39)
            hover = rect.collidepoint(pg.mouse.get_pos())
            box(screen,rect,GOLD if active else (70,73,81) if hover else (46,48,53),8)
            label(screen,text,*rect.center,16,INK if active else ICE,True,True)
            buttons[key] = rect
        label(screen,"SESSION SETTINGS" if live else "ARENA    /    DRIVE",42,37,15,GOLD,True)
        label(screen,mode if mode not in ("Raw SARSA","Assisted drive") else "Agent playback",42,61,29,ICE,True)
        for i,route in enumerate(PACES):
            button(route,route.title(),42+120*i,115,112,view.route==route)
        for i,(key,title,*_) in enumerate(items):
            y=174+51*i
            label(screen,title,43,y+6,18,ICE)
            button((key,-1),"−",218,y,42)
            label(screen,f"{draft[key]:g}"+("×" if key=="rate" else ""),300,y+19,18,ICE,True,True)
            button((key,1),"+",340,y,42)
        if spectator:
            button("car", f"Car style    {view.car_style+1} / 4     >",42,378,340)
        button("sky","Night" if view.night else "Sunset",42,438,164)
        button("radar","Radar on" if view.show_radar else "Radar off",218,438,164)
        if mode in ("Assisted drive","Raw SARSA"):
            button("assist","Proximity checks   "+("ON" if draft["assist"] else "OFF"),42,487,340)
        else:
            label(screen,"M   Road     N   Sky     R   Radar",44,497,17,MUTED)
        button("apply","Apply changes" if live else "Start drive    /    Enter",42,553,232,True)
        button("close","Cancel" if live else "Exit",286,553,96)
        box(screen,(438,534,618,90))
        hint = "Arrows or WASD    ·    Tap to steer, hold to change speed." if mode=="Manual drive" else "Up / down adjusts pace. The policy steers."
        if spectator:
            hint = "The agent steers and sets speed. Playback changes time only."
        label(screen,hint,458,545,18,ICE,True)
        label(screen,"Tab   Settings      Esc   Exit" if spectator else "Tab   Settings      P   Pause      R   Radar      Esc   Exit",458,581,17,MUTED)
        pg.display.flip()
        for event in pg.event.get():
            choice = None
            if event.type == pg.QUIT:
                if live:
                    pg.event.post(pg.event.Event(pg.QUIT))
                return False
            if event.type == pg.MOUSEBUTTONDOWN and event.button==1:
                choice=next((key for key,rect in buttons.items() if rect.collidepoint(event.pos)),None)
            if event.type == pg.KEYDOWN:
                k = {pg.K_KP_PLUS:pg.K_EQUALS, pg.K_PLUS:pg.K_EQUALS,
                     pg.K_KP_MINUS:pg.K_MINUS}.get(event.key,event.key)
                choice={pg.K_RETURN:"apply",pg.K_KP_ENTER:"apply",pg.K_ESCAPE:"close",
                        pg.K_n:"sky",pg.K_r:"radar",pg.K_TAB:"apply"}.get(k)
                if k in (pg.K_m,pg.K_SLASH):
                    cycle(draft)
                for key,_,_,_,_,minus,plus in items:
                    if k in (minus,plus):
                        choice=(key,1 if k==plus else -1)
            if choice=="apply":
                settings.update(draft)
                view.route = draft["route"]
                return True
            if choice=="close":
                view.route,view.night,view.show_radar,view.car_style=original
                return False
            if choice in PACES:
                draft.update(route=choice,target_speed=PACES[choice])
            elif choice=="car":
                view.car_style = (view.car_style + 1) % 4
            elif choice=="sky":
                view.night=not view.night
            elif choice=="radar":
                view.show_radar=not view.show_radar
            elif choice=="assist":
                draft["assist"]=not draft["assist"]
            elif isinstance(choice,tuple):
                for key,_,step,low,high,*_ in items:
                    if key==choice[0]:
                        draft[key]=round(min(high,max(low,draft[key]+step*choice[1])),2)
