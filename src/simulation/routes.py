"""Perspective road renderer using the same centreline as the native physics."""
from functools import lru_cache
from math import sin
import random

import pygame as pg

from src.simulation.scenery import light
from src.simulation.traffic import offset, slope

HORIZON = 190
FOCAL = 790


@lru_cache(maxsize=24)
def facade(style, night):
    """Street-facing floors with deterministic window patterns."""
    rng = random.Random(style)
    image = pg.Surface((180, 320))
    image.fill((25,32,45) if night else (103,97,100))
    for y in range(8, 276, 24):
        for x in range(5, 173, 22):
            tint = rng.choice([(253,190,106),(255,220,155),(94,143,172)]) if rng.random()<.32 else (42,57,75)
            if not night:
                tint = rng.choice([(89,107,128),(164,141,135),(207,159,137)])
            pg.draw.rect(image,tint,(x,y,17,17))
    sign = ["METRO", "PARK", "STUDIO", "CENTRAL", "MARKET", "HOTEL"][style]
    image.fill((15,24,33),(0,276,180,44))
    colour = [(116,244,198),(255,186,94),(248,232,204)][style%3]
    image.fill(colour,(0,276,180,3))
    text = pg.font.Font(None,28).render(sign,True,colour)
    image.blit(text,text.get_rect(center=(90,299)))
    return image


@lru_cache(maxsize=150)
def tree(height, night):
    image = pg.Surface((height,height),pg.SRCALPHA)
    rng = random.Random(74)
    pg.draw.line(image,(40,33,24),(height//2,height),(height//2,height//4),max(2,height//15))
    # Seeded clusters keep each roadside canopy stable as the camera passes.
    for _ in range(64):
        x,y = rng.uniform(.27,.73),rng.uniform(.15,.6)
        t = rng.randrange(16)
        base = (12+t,26+t,24+t) if night else (31+t,47+t,32+t)
        pg.draw.circle(image,base,(int(height*x),int(height*y)),max(2,int(height*.103)))
        for _ in range(16):
            f = rng.randrange(0,18 if night else 38)
            leaf = (base[0]+f,base[1]+f,base[2]+f//2)
            pg.draw.circle(image,leaf,(int(height*(x+rng.uniform(-.12,.12))),
                           int(height*(y+rng.uniform(-.14,.07)))),max(1,int(height*.023)))
    return image


@lru_cache(maxsize=18)
def gantry(name, night):
    tile = pg.Surface((500,87))
    tile.fill((14,72,61) if not night else (9,59,57))
    pg.draw.rect(tile,(218,242,238),tile.get_rect(),4,8)
    for i, line in enumerate((name, "↑             ↑             ↑             ↑")):
        text = pg.font.SysFont('segoeui',29 if i==0 else 24,True).render(line,True,(252,251,237))
        tile.blit(text,text.get_rect(center=(250,24+i*36)))
    return tile


def draw_route(view, distance, lateral, camera=None):
    screen, name, night = view.screen, view.route, view.night
    camera = 6 + ((lateral if camera is None else camera) - 6)*.94
    centre = offset(name,distance)
    tangent = slope(name,distance)
    cache = {}

    def project(side,z,height=0):
        if z not in cache:
            scale = FOCAL/(z+13)
            bend = offset(name,distance+z)-centre-tangent*z
            cache[z] = (scale,540+(bend-camera)*scale)
        scale, origin = cache[z]
        return round(origin+side*scale), round(HORIZON+(3.89-height)*scale)

    def strip(x0,x1,z0,z1,color):
        pg.draw.polygon(screen,color,[project(x0,z0),project(x1,z0),project(x1,z1),project(x0,z1)])

    sky = view.skies[night]
    screen.blit(sky,(0,0))
    if name!='express':
        screen.fill(((26,36,32) if night else (78,91,61)) if name=='highway' else (64,65,72),
                    (0,HORIZON,1080,459))
    # Mask textured pavement with two polygons sampled along the curved lane.
    edge = 3.3 if name=='city' else 3.05
    pavement = view.pavement[night]
    scratch = view._layer
    scratch.fill((255,0,255))
    scratch.blit(pavement,(0,HORIZON))
    depths = [-6]+list(range(-4,80,3))+list(range(80,245,6))+[800]
    for x,outer in [(-edge,0),(12+edge,1080)]:
        points = [(outer,648),(outer,HORIZON),project(x,800)]
        points.extend(project(x,d) for d in reversed(depths))
        points.append((outer,project(x,-6)[1]))
        pg.draw.polygon(scratch,(255,0,255),points)
    screen.blit(scratch,(0,0))
    if night:
        light(screen,project(lateral,6),205,(28,33,41),.46)
    for i in reversed(range(-1,25)):
        z = i*10-distance%10
        section = i+int(distance//10)
        start,end = max(z,-6),max(z+10,-6)
        if start>=end:
            continue
        for x in (2,6,10):
            strip(x-.075,x+.075,start,max(start,z+3.6),(222,224,228))
            if -6<z<55:
                pg.draw.circle(screen,(245,245,245),project(x,z),max(1,round(28/(z+13))))
        for side,sign in [(-2,-1),(14,1)]:
            strip(side,side+sign*.14,start,end,(245,186,76) if sign<0 else (236,235,225))
            rail = side+sign*.85
            if name=='city':
                strip(rail,side+sign*6,start,end,(73,73,79) if night else (166,155,142))
                strip(rail,rail+.22*sign,start,end,(211,197,165))
            else:
                if name=='highway':
                    strip(side+sign*.18,rail,start,end,(52,52,53))
                for low,high,tint in [(0,.27,(59,61,68)),(.5,.68,(108,117,127)),(.68,.75,(207,197,172))]:
                    pg.draw.polygon(screen,tint,[project(rail,start,low),project(rail,end,low),
                                                  project(rail,end,high),project(rail,start,high)])
            if z<=-6:
                continue
            scale=FOCAL/(z+13)
            post=max(1,round(scale*.12))
            if name=='city':
                wall=side+sign*5.2
                style=(section*5+sign)%6
                height=11+style*3
                a,b=project(wall,z,height),project(wall,z+10,height)
                near,far=project(wall,z),project(wall,z+10)
                pg.draw.polygon(screen,(26,30,42) if night else (102,99,110),[a,b,far,near])
                width=abs(a[0]-b[0])
                if width>3 and min(a[0],b[0])<1080 and max(a[0],b[0])>0:
                    # Thin vertical strips keep the shopfronts in perspective.
                    tile=facade(style,night)
                    for part in range(6):
                        x0,y0=project(wall,z+part*10/6,height)
                        x1,y1=project(wall,z+(part+1)*10/6)
                        if abs(x0-x1) and y1>y0 and -200<min(x0,x1)<1080:
                            portion=tile.subsurface(((5-part if sign>0 else part)*30,0,30,320))
                            screen.blit(pg.transform.scale(portion,(abs(x1-x0)+1,y1-y0)),(min(x0,x1),y0))
            else:
                pg.draw.line(screen,(89,96,104),project(rail,z,.2),project(rail,z,.94),post)
                pg.draw.circle(screen,(255,177,65),project(rail,z,.93),max(1,post//2))
            if name=='highway' or (name=='city' and section%3==0):
                x,y=project(side+sign*(4 if name=='highway' else 2.4),z)
                size=max(8,int(scale*(5+sin(section))//8)*8)
                if -size<x<1080+size:
                    screen.blit(tree(size,night),(x-size//2,y-size))
            if section% (2 if name=='city' else 3)==0:
                pole=rail+sign*.26
                tip=project(pole-sign*1.85,z,5.9)
                pg.draw.lines(screen,(38,42,49),False,[project(pole,z),project(pole,z,5.1),
                              project(pole-sign*.8,z,5.85),tip],post)
                light(screen,tip,max(3,int(scale*.94)),(255,181,95))
                pg.draw.line(screen,(255,242,203),tip,project(pole-sign*1.22,z,5.9),max(1,post))
                if night:
                    light(screen,project(rail-sign,z),max(6,int(scale*1.8)),(59,40,18),.26)
        if name=='city' and section%9==0 and z>0:
            for j in range(20):
                strip(-1.8+j*.8,-1.35+j*.8,z,z+2.3,(217,213,198))
        if name!='city' and section%16==4 and z>0:
            for x in (-2.8,14.8):
                pg.draw.line(screen,(82,85,89),project(x,z),project(x,z,6.8),max(1,int(scale*.23)))
            pg.draw.line(screen,(133,137,137),project(-2.8,z,6.8),project(14.8,z,6.8),post)
            sign=gantry("E 8    /    Bay Express" if name=='express' else "H 4    /    North Valley",night)
            tile=pg.transform.smoothscale(sign,(round(13*scale),round(2.3*scale)))
            screen.blit(tile,tile.get_rect(center=project(6,z,6.5)))
    return project
