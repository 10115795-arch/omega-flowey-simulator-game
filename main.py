#pgzero

import math
import random
import time
import os

import pygame
from pygame import Rect
from pgzero.actor import Actor
from pgzero.keyboard import keyboard, keys
from pgzero.clock import clock

WIDTH = 960
HEIGHT = 540

# -----------------------
# settings
# -----------------------
PLAYER_MAX_HITS = 20  # how many hits before game over

# probabilities for fight button
FIGHT_PROBS = {
    "kill": 0.001,   # 0.1 percent
    "d2000": 0.10,   # 10 percent
    "d1000": 0.20,   # 20 percent
    "d500":  0.30,   # 30 percent
    # the rest is -100
}

fight_button = None  # dict or None

# -----------------------
# global state
# -----------------------
state = "intro"

player = {
    "x": WIDTH // 2,
    "y": HEIGHT - 120,
    "vx": 0.0,
    "vy": 0.0,
    "acc": 1200.0,
    "max_speed": 420.0,
    "friction": 8.5,
    "r": 12,
    "inv": 0.0,
    "dash_cd": 0.0,
    "hits": 0,
    "hp_max": PLAYER_MAX_HITS,
    "hp": PLAYER_MAX_HITS,
}

boss = {
    "x": WIDTH // 2,
    "y": 110,
    "hp": 3000,
    "hp_max": 3000,
    "phase": 1,
    "shake": 0.0,
    "flash": 0.0,
}

orbs = []
lasers = []
bombs = []
eye_parts = []
particles = []
messages = []

timers = {
    "p1": 0.0,
    "p2": 0.0,
    "p_final": 0.0,
    "intro": 0.0,
    "fight_btn": 0.0,
}

# -----------------------
# images
# -----------------------
boss_actor = None
bomb_actor = None
soul_actor = None
fight_actor = None
gameover_surface = None


def load_sprites():
    global boss_actor, bomb_actor, soul_actor, fight_actor, gameover_surface

    # boss
    try:
        boss_actor = Actor("boss_face")
        boss_actor.pos = (boss["x"], boss["y"])
        print("DEBUG: boss_face loaded")
    except Exception as e:
        boss_actor = None
        print("DEBUG: boss_face not loaded:", e)

    # bomb face (optional)
    try:
        bomb_actor = Actor("bomb_face")
        print("DEBUG: bomb_face loaded")
    except Exception:
        bomb_actor = None

    # soul (optional)
    try:
        soul_actor = Actor("soul")
        print("DEBUG: soul loaded")
    except Exception:
        soul_actor = None

    # fight button
    try:
        fight_actor = Actor("fight")
        fight_actor.pos = (WIDTH // 2, HEIGHT - 60)
        print("DEBUG: fight loaded")
    except Exception as e:
        fight_actor = None
        print("DEBUG: fight not loaded:", e)

    # game over image
    try:
        path = os.path.join("images", "gameover.png")
        if os.path.isfile(path):
            surf = pygame.image.load(path).convert_alpha()
            w = WIDTH
            h = int(surf.get_height() * (w / surf.get_width()))
            gameover_surface = pygame.transform.smoothscale(surf, (w, h))
            print("DEBUG: gameover.png loaded")
        else:
            gameover_surface = None
            print("DEBUG: gameover.png not found")
    except Exception as e:
        gameover_surface = None
        print("DEBUG: error loading gameover.png:", e)


load_sprites()

# -----------------------
# utils
# -----------------------
def clamp(v, a, b):
    return max(a, min(b, v))


def dist(ax, ay, bx, by):
    return math.hypot(ax - bx, ay - by)


def push(msg, dur=2.5):
    messages.append((msg, time.time() + dur))


def spawn_orb(x, y, angle, speed=180, ttl=6.0, r=6, color=(190, 190, 255)):
    orbs.append(
        {
            "x": x,
            "y": y,
            "vx": math.cos(angle) * speed,
            "vy": math.sin(angle) * speed,
            "r": r,
            "ttl": ttl,
            "color": color,
        }
    )


def spawn_circle(x, y, count, speed, offset=0.0):
    for i in range(count):
        a = (i / count) * 2 * math.pi + offset
        spawn_orb(x, y, a, speed)


def spawn_spiral(x, y, count, speed, revs=2, offset=0.0):
    for i in range(count):
        a = (i / count) * 2 * math.pi * revs + offset
        spawn_orb(x, y, a, speed, ttl=6.0, r=5)


def spawn_aimed_burst(x, y, tx, ty, count=6, spread=0.12, speed=260):
    base = math.atan2(ty - y, tx - x)
    for i in range(count):
        ang = (
            base
            + (i - (count - 1) / 2) * spread
            + random.uniform(-0.02, 0.02)
        )
        spawn_orb(x, y, ang, speed)


def spawn_laser(x, y, ang, length=1200, ttl=0.9, thick=10):
    lasers.append(
        {
            "x": x,
            "y": y,
            "angle": ang,
            "len": length,
            "ttl": ttl,
            "thick": thick,
        }
    )


def spawn_bomb(x, y, vy=120, ttl=1.4, face=False):
    bombs.append(
        {"x": x, "y": y, "vy": vy, "ttl": ttl, "flash": 0.0, "face": face}
    )


def spawn_face_bomb_cluster(cx, cy, n=10):
    for _ in range(n):
        spawn_bomb(
            cx + random.uniform(-160, 160),
            cy - random.uniform(0, 200),
            vy=80 + random.uniform(10, 120),
            ttl=1.2 + random.random() * 0.8,
            face=True,
        )


def spawn_eye_parts():
    eye_parts.clear()
    for _ in range(10):
        eye_parts.append(
            {
                "a": random.random() * 2 * math.pi,
                "r": random.uniform(48, 110),
                "speed": random.uniform(0.4, 1.4),
            }
        )


def spawn_explosion(x, y, n=14, force=120):
    for _ in range(n):
        a = random.random() * 2 * math.pi
        speed = force * random.uniform(0.4, 1.2)
        particles.append(
            {
                "x": x,
                "y": y,
                "vx": math.cos(a) * speed,
                "vy": math.sin(a) * speed,
                "t": 0.0,
                "dur": 0.6,
            }
        )


# -----------------------
# fight button
# -----------------------
def spawn_fight_button():
    global fight_button
    x = clamp(player["x"] + random.uniform(-120, 120), 100, WIDTH - 100)
    y = clamp(player["y"] + random.uniform(-80, 80), 80, HEIGHT - 60)
    fight_button = {"x": x, "y": y, "ttl": 6.0, "pulse": 0.0}
    print("DEBUG: fight_button spawned at", x, y)


def resolve_fight_button():
    global fight_button, state
    if fight_button is None:
        return

    fight_button = None

    r = random.random()

    p_kill = FIGHT_PROBS["kill"]
    p_2000 = FIGHT_PROBS["d2000"]
    p_1000 = FIGHT_PROBS["d1000"]
    p_500 = FIGHT_PROBS["d500"]

    t0 = p_kill
    t1 = t0 + p_2000
    t2 = t1 + p_1000
    t3 = t2 + p_500

    if r < t0:
        dmg = boss["hp"]
        msg = "FIGHT: KILL"
    elif r < t1:
        dmg = 2000
        msg = "FIGHT: -2000"
    elif r < t2:
        dmg = 1000
        msg = "FIGHT: -1000"
    elif r < t3:
        dmg = 500
        msg = "FIGHT: -500"
    else:
        dmg = 100
        msg = "FIGHT: -100"

    old_hp = boss["hp"]
    boss["hp"] = max(0, boss["hp"] - dmg)
    spawn_explosion(boss["x"], boss["y"], n=24, force=260)
    boss["shake"] = 40
    push(msg, 2.0)
    print("DEBUG: fight damage", dmg, "hp", old_hp, "->", boss["hp"])

    if boss["hp"] <= 0 and state not in ("victory", "gameover"):
        state = "victory"
        push("Boss defeated", 3.0)


# -----------------------
# transitions
# -----------------------
def start_intro():
    global state
    state = "intro"
    timers["intro"] = 0.0
    messages.clear()
    spawn_eye_parts()
    push("Wake up...", 2.4)


def start_fight():
    global state
    state = "fight"
    timers["p1"] = timers["p2"] = timers["p_final"] = 0.0
    orbs.clear()
    lasers.clear()
    bombs.clear()
    particles.clear()
    spawn_eye_parts()
    push("Fight!", 1.4)


def restart():
    global state, fight_button
    state = "intro"
    fight_button = None

    player["x"] = WIDTH // 2
    player["y"] = HEIGHT - 120
    player["vx"] = 0.0
    player["vy"] = 0.0
    player["inv"] = 0.0
    player["dash_cd"] = 0.0
    player["hits"] = 0
    player["hp"] = player["hp_max"]

    boss["hp"] = boss["hp_max"]
    boss["phase"] = 1
    boss["shake"] = 0.0
    boss["flash"] = 0.0

    orbs.clear()
    lasers.clear()
    bombs.clear()
    particles.clear()
    eye_parts.clear()
    messages.clear()

    for k in timers:
        timers[k] = 0.0

    spawn_eye_parts()
    push("Wake up...", 2.4)


start_intro()

# -----------------------
# update
# -----------------------
def update(dt):
    global state, fight_button

    now = time.time()
    while messages and messages[0][1] < now:
        try:
            messages.pop(0)
        except Exception:
            break

    if state == "gameover":
        return

    if player["inv"] > 0:
        player["inv"] = max(0.0, player["inv"] - dt)
    if player["dash_cd"] > 0:
        player["dash_cd"] = max(0.0, player["dash_cd"] - dt)
    if boss["shake"] > 0:
        boss["shake"] = max(0.0, boss["shake"] - 80 * dt)
    if boss["flash"] > 0:
        boss["flash"] = max(0.0, boss["flash"] - dt)

    if state == "intro":
        timers["intro"] += dt
        if timers["intro"] > 2.4:
            start_fight()
        return

    # player movement
    ax = ay = 0.0
    if keyboard.left or keyboard.a:
        ax -= player["acc"]
    if keyboard.right or keyboard.d:
        ax += player["acc"]
    if keyboard.up or keyboard.w:
        ay -= player["acc"]
    if keyboard.down or keyboard.s:
        ay += player["acc"]

    player["vx"] += ax * dt
    player["vy"] += ay * dt

    spd = math.hypot(player["vx"], player["vy"])
    if spd > player["max_speed"]:
        s = player["max_speed"] / spd
        player["vx"] *= s
        player["vy"] *= s

    player["vx"] -= player["vx"] * min(player["friction"] * dt, 0.99)
    player["vy"] -= player["vy"] * min(player["friction"] * dt, 0.99)

    player["x"] += player["vx"] * dt
    player["y"] += player["vy"] * dt
    player["x"] = clamp(player["x"], 12, WIDTH - 12)
    player["y"] = clamp(player["y"], 12, HEIGHT - 12)

    # boss patterns
    if boss["phase"] == 1:
        timers["p1"] += dt
        if timers["p1"] > 1.1:
            timers["p1"] = 0.0
            spawn_circle(boss["x"], boss["y"], 10, 150, offset=random.random() * 1.2)
            spawn_aimed_burst(
                boss["x"], boss["y"], player["x"], player["y"],
                count=5, spread=0.18, speed=220
            )
            if random.random() < 0.28:
                spawn_bomb(
                    boss["x"] + random.uniform(-60, 60),
                    boss["y"] + random.uniform(-40, 40),
                    vy=60 + random.uniform(20, 120),
                    ttl=1.3,
                    face=random.random() < 0.6,
                )
    elif boss["phase"] == 2:
        timers["p2"] += dt
        if timers["p2"] > 0.6:
            timers["p2"] = 0.0
            spawn_spiral(boss["x"], boss["y"], 22, 180, revs=2, offset=random.random() * 2.0)
            if random.random() < 0.75:
                spawn_laser(
                    boss["x"],
                    boss["y"],
                    random.random() * 2 * math.pi,
                    length=1200,
                    ttl=1.0,
                    thick=18,
                )
            if random.random() < 0.6:
                spawn_face_bomb_cluster(random.uniform(120, WIDTH - 120), -30)
    else:
        timers["p_final"] += dt
        if timers["p_final"] > 0.45:
            timers["p_final"] = 0.0
            spawn_circle(boss["x"], boss["y"], 14, 200, offset=random.random() * 2.0)
            spawn_spiral(boss["x"], boss["y"], 30, 210, revs=3, offset=random.random() * 2.0)
            if random.random() < 0.9:
                for _ in range(3):
                    spawn_aimed_burst(
                        boss["x"],
                        boss["y"],
                        player["x"],
                        player["y"],
                        count=3,
                        spread=0.06,
                        speed=300,
                    )
            if random.random() < 0.9:
                spawn_face_bomb_cluster(random.uniform(80, WIDTH - 80), -30)

    # fight button spawn
    if state in ("fight", "phase2", "final"):
        timers["fight_btn"] += dt
        if timers["fight_btn"] > 4.0 and fight_button is None:
            timers["fight_btn"] = 0.0
            if random.random() < 0.25:
                spawn_fight_button()

    # fight button update
    if fight_button is not None:
        fight_button["ttl"] -= dt
        fight_button["pulse"] += dt
        if fight_button["ttl"] <= 0:
            print("DEBUG: fight_button expired")
            fight_button = None

    # orbs
    for o in orbs[:]:
        o["x"] += o["vx"] * dt
        o["y"] += o["vy"] * dt
        o["ttl"] -= dt
        if (
            o["ttl"] <= 0
            or o["x"] < -80
            or o["x"] > WIDTH + 80
            or o["y"] < -80
            or o["y"] > HEIGHT + 80
        ):
            try:
                orbs.remove(o)
            except Exception:
                pass
            continue
        if (
            player["inv"] <= 0
            and dist(o["x"], o["y"], player["x"], player["y"]) < (o["r"] + player["r"])
        ):
            try:
                orbs.remove(o)
            except Exception:
                pass
            hit_player()

    # lasers
    for L in lasers[:]:
        L["ttl"] -= dt
        if L["ttl"] <= 0:
            try:
                lasers.remove(L)
            except Exception:
                pass
            continue
        sx, sy = L["x"], L["y"]
        ex = sx + math.cos(L["angle"]) * L["len"]
        ey = sy + math.sin(L["angle"]) * L["len"]
        seg2 = (ex - sx) ** 2 + (ey - sy) ** 2
        if seg2 > 0:
            t = (
                (player["x"] - sx) * (ex - sx)
                + (player["y"] - sy) * (ey - sy)
            ) / seg2
            t = clamp(t, 0.0, 1.0)
            projx = sx + (ex - sx) * t
            projy = sy + (ey - sy) * t
            if (
                player["inv"] <= 0
                and dist(player["x"], player["y"], projx, projy)
                < (L["thick"] / 2 + player["r"])
            ):
                hit_player()

    # bombs
    for b in bombs[:]:
        b["y"] += b["vy"] * dt
        b["ttl"] -= dt
        b["flash"] += dt
        if b["ttl"] <= 0:
            for i in range(20):
                a = (i / 20.0) * 2 * math.pi + random.uniform(-0.12, 0.12)
                speed = 150 + random.uniform(-30, 90)
                spawn_orb(
                    b["x"],
                    b["y"],
                    a,
                    speed=speed,
                    ttl=4.0,
                    r=6,
                    color=(255, 200, 120),
                )
            try:
                bombs.remove(b)
            except Exception:
                pass
            spawn_explosion(b["x"], b["y"], n=14, force=180)
        else:
            if (
                player["inv"] <= 0
                and dist(b["x"], b["y"], player["x"], player["y"]) < 18
            ):
                b["ttl"] = 0

    # particles
    for p in particles[:]:
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["t"] += dt
        if p["t"] > p["dur"]:
            try:
                particles.remove(p)
            except Exception:
                pass

    for ep in eye_parts:
        ep["a"] += ep["speed"] * dt


# -----------------------
# player damage and input
# -----------------------
def hit_player():
    global state
    if player["inv"] > 0 or state in ("gameover", "victory"):
        return

    player["inv"] = 1.0
    player["vx"] = 0.0
    player["vy"] = 0.0
    player["hits"] += 1
    player["hp"] = max(0, player["hp"] - 1)
    boss["shake"] = 32
    boss["flash"] = 0.5
    push("Hit!", 0.8)
    print("DEBUG: hit", player["hits"], "hp", player["hp"])

    if player["hits"] >= player["hp_max"] or player["hp"] <= 0:
        state = "gameover"
        push("You died", 3.0)
        print("DEBUG: GAME OVER")


def on_key_down(key):
    global state, fight_button

    if key == keys.R:
        restart()
        return

    # activate fight with E key if near
    if (
        key == keys.E
        and fight_button is not None
        and state not in ("intro", "gameover")
    ):
        if dist(player["x"], player["y"], fight_button["x"], fight_button["y"]) < 100:
            resolve_fight_button()
            return

    # normal attack with space
    if key == keys.SPACE and state not in ("intro", "gameover"):
        if dist(player["x"], player["y"], boss["x"], boss["y"]) < 120:
            dmg = 300
            old_hp = boss["hp"]
            boss["hp"] = max(0, boss["hp"] - dmg)
            spawn_explosion(boss["x"], boss["y"], n=18, force=200)
            boss["shake"] = 30
            push("Hit boss", 0.6)
            print("DEBUG: space damage", dmg, "hp", old_hp, "->", boss["hp"])
            if boss["hp"] <= 0 and state != "victory":
                state = "victory"
                push("Boss defeated", 3.0)


def on_mouse_down(pos, button):
    global fight_button

    # dash
    if player["dash_cd"] <= 0 and state not in ("intro", "gameover"):
        nx = clamp(pos[0], 20, WIDTH - 20)
        ny = clamp(pos[1], 20, HEIGHT - 20)
        player["x"] = nx
        player["y"] = ny
        player["vx"] = 0.0
        player["vy"] = 0.0
        player["dash_cd"] = 0.9
        player["inv"] = 0.18
        push("Dash", 0.4)

    # click on fight button
    if fight_button is not None:
        btn_w, btn_h = 180, 60
        fx, fy = fight_button["x"], fight_button["y"]
        rect = Rect((fx - btn_w // 2, fy - btn_h // 2), (btn_w, btn_h))
        if rect.collidepoint(pos):
            resolve_fight_button()
            return


# -----------------------
# drawing
# -----------------------
def draw_monitor(cx, cy):
    mw, mh = 440, 220
    mx = cx - mw // 2
    my = cy - mh // 2
    screen.draw.filled_rect(Rect((mx, my), (mw, mh)), (20, 18, 20))
    screen.draw.rect(Rect((mx, my), (mw, mh)), (220, 160, 20))

    if boss_actor:
        boss_actor.pos = (cx, cy)
        boss_actor.draw()
    else:
        screen.draw.text("BOSS", center=(cx, cy - 20), fontsize=32, color="white")


def draw_player():
    if player["inv"] > 0 and int(time.time() * 14) % 2 == 0:
        return

    if soul_actor:
        soul_actor.pos = (player["x"], player["y"])
        soul_actor.draw()
    else:
        hx = player["x"]
        hy = player["y"]
        r = player["r"]
        screen.draw.filled_circle((hx - r // 2, hy), r, (220, 20, 60))
        screen.draw.filled_circle((hx + r // 2, hy), r, (220, 20, 60))
        screen.draw.filled_rect(Rect((hx - r, hy), (r * 2, r)), (220, 20, 60))


def draw():
    screen.clear()
    screen.fill((8, 8, 12))

    if state == "gameover":
        if gameover_surface:
            h = gameover_surface.get_height()
            screen.surface.blit(gameover_surface, (0, max(0, (HEIGHT - h) // 2)))
        else:
            screen.draw.text(
                "GAME OVER",
                center=(WIDTH // 2, HEIGHT // 2 - 40),
                fontsize=72,
                color="white",
            )
            screen.draw.text(
                "Dont lose hope!",
                center=(WIDTH // 2, HEIGHT // 2 + 40),
                fontsize=28,
                color="white",
            )
        screen.draw.text(
            "Press R to restart",
            center=(WIDTH // 2, HEIGHT - 40),
            fontsize=20,
            color="white",
        )
        return

    sx = random.uniform(-boss["shake"], boss["shake"]) if boss["shake"] > 0 else 0
    sy = random.uniform(-boss["shake"], boss["shake"]) if boss["shake"] > 0 else 0
    draw_monitor(boss["x"] + sx, boss["y"] + sy)

    # bombs
    for b in bombs:
        f = clamp(1.0 - b["ttl"], 0.0, 1.0)
        color = (255, 140 + int(115 * f), 60)
        if b["face"] and bomb_actor:
            bomb_actor.pos = (b["x"], b["y"])
            bomb_actor.draw()
        else:
            screen.draw.filled_circle((b["x"], b["y"]), 12, color)
            screen.draw.circle((b["x"], b["y"]), 16, (200, 80, 40))

    # orbs
    for o in orbs:
        screen.draw.filled_circle((o["x"], o["y"]), o["r"], o["color"])
        screen.draw.circle(
            (o["x"], o["y"]), max(1, int(o["r"] * 1.6)), (100, 100, 160)
        )

    # lasers
    for L in lasers:
        ex = L["x"] + math.cos(L["angle"]) * L["len"]
        ey = L["y"] + math.sin(L["angle"]) * L["len"]
        screen.draw.line((L["x"], L["y"]), (ex, ey), max(2, int(L["thick"])))
        screen.draw.line(
            (L["x"], L["y"]), (ex, ey), max(1, int(L["thick"] // 3))
        )

    # particles
    for p in particles:
        alpha = 1.0 - (p["t"] / p["dur"])
        r = max(1, int(3 * alpha + 1))
        screen.draw.filled_circle((p["x"], p["y"]), r, (255, 200, 100))

    # player
    draw_player()

    # fight button
    if fight_button is not None:
        fx = fight_button["x"]
        fy = fight_button["y"]
        s = 1.0 + 0.1 * math.sin(fight_button["pulse"] * 6.0)
        base_w, base_h = 180, 60
        w = int(base_w * s)
        h = int(base_h * s)
        x = int(fx - w // 2)
        y = int(fy - h // 2)
        if fight_actor:
            fight_actor.pos = (fx, fy)
            fight_actor.draw()
        else:
            screen.draw.filled_rect(Rect((x, y), (w, h)), (255, 120, 0))
            screen.draw.text("FIGHT", center=(fx, fy), fontsize=32, color="black")

    # HUD boss hp
    bar_w = 540
    bar_h = 18
    bx = WIDTH // 2 - bar_w // 2
    by = 6
    screen.draw.filled_rect(Rect((bx, by), (bar_w, bar_h)), (30, 30, 30))
    frac = clamp(boss["hp"] / boss["hp_max"], 0, 1)
    screen.draw.filled_rect(
        Rect((bx, by), (int(bar_w * frac), bar_h)), (200, 40, 40)
    )
    screen.draw.text(
        "Boss HP: {}".format(boss["hp"]),
        (bx + 8, by - 2),
        fontsize=16,
        color="white",
    )

    # player hp
    screen.draw.text(
        "Lives: {}/{}".format(player["hp"], player["hp_max"]),
        (8, HEIGHT - 28),
        fontsize=18,
        color="white",
    )

    # messages
    if messages:
        screen.draw.text(
            messages[-1][0],
            center=(WIDTH // 2, HEIGHT - 36),
            fontsize=30,
            color="white",
        )

    if state == "intro":
        screen.draw.text(
            "INTRO...",
            center=(WIDTH // 2, HEIGHT // 2),
            fontsize=48,
            color="yellow",
        )
    if state == "victory":
        screen.draw.text(
            "VICTORY",
            center=(WIDTH // 2, HEIGHT // 2),
            fontsize=64,
            color="white",
        )
        screen.draw.text(
            "Press R to restart",
            center=(WIDTH // 2, HEIGHT // 2 + 60),
            fontsize=22,
            color="white",
        )


# -----------------------
# cleanup
# -----------------------
def clean():
    if len(orbs) > 1200:
        del orbs[0:600]
    if len(particles) > 1500:
        del particles[0:800]


clock.schedule_interval(clean, 2.0)
