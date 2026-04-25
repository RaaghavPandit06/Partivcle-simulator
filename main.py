import pygame
import random
import math
import sys
from dataclasses import dataclass
from typing import List

WIDTH, HEIGHT = 1200, 750
FPS = 60
MAX_PARTICLES = 8000

TYPES = {
    1: ("FIRE",     -0.05, 0.97,  (2, 5), 120),
    2: ("SPARK",     0.15, 0.99,  (1, 3),  80),
    3: ("SNOW",      0.04, 0.995, (2, 4), 400),
    4: ("PLASMA",    0.0,  0.98,  (3, 6), 200),
    5: ("CONFETTI",  0.08, 0.98,  (3, 7), 300),
}

def hsv_to_rgb(h, s, v):
    h = h % 360
    c = v * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = v - c
    if   h < 60:  r,g,b = c,x,0
    elif h < 120: r,g,b = x,c,0
    elif h < 180: r,g,b = 0,c,x
    elif h < 240: r,g,b = 0,x,c
    elif h < 300: r,g,b = x,0,c
    else:         r,g,b = c,0,x
    return (int((r+m)*255), int((g+m)*255), int((b+m)*255))

def color_for(ptype, age, lifetime, extra=0):
    t = age / max(lifetime, 1)
    if ptype == 1:
        if t < 0.2:   return hsv_to_rgb(60,  0.2, 1.0)
        elif t < 0.4: return hsv_to_rgb(50,  0.8, 1.0)
        elif t < 0.6: return hsv_to_rgb(25,  1.0, 0.95)
        elif t < 0.8: return hsv_to_rgb(10,  1.0, 0.7)
        else:         return hsv_to_rgb(0,   0.3, 0.3)
    elif ptype == 2:
        if t < 0.3:   return (255, 255, 200)
        elif t < 0.7: return hsv_to_rgb(45, 0.9, 1.0)
        else:         return hsv_to_rgb(30, 0.7, 0.5)
    elif ptype == 3:
        return hsv_to_rgb(210, 0.1 + t*0.2, 1.0 - t*0.5)
    elif ptype == 4:
        return hsv_to_rgb((extra + age * 2) % 360, 0.8, 1.0 - t*0.5)
    elif ptype == 5:
        return hsv_to_rgb(extra, 0.9, 0.9 - t*0.4)
    return (255, 255, 255)


@dataclass
class Particle:
    x: float; y: float; vx: float; vy: float
    age: int; lifetime: int; size: float; ptype: int
    extra: float = 0.0; drag: float = 0.98; gscale: float = 0.1

    @property
    def alive(self): return self.age < self.lifetime

    def update(self, gravity_on, grav_well=None):
        self.age += 1
        if gravity_on:
            self.vy += 0.18 * self.gscale
        if grav_well:
            wx, wy = grav_well
            dx, dy = wx - self.x, wy - self.y
            dist2 = dx*dx + dy*dy + 1
            s = 12000 / dist2
            self.vx += dx / math.sqrt(dist2) * s
            self.vy += dy / math.sqrt(dist2) * s
        if self.ptype == 1:
            self.vx += random.uniform(-0.3, 0.3)
        if self.ptype == 3:
            self.vx += math.sin(self.age * 0.05 + self.extra) * 0.04
        self.vx *= self.drag; self.vy *= self.drag
        self.x += self.vx;    self.y += self.vy
        if self.x < 0:        self.x = 0;      self.vx *= -0.5
        elif self.x > WIDTH:  self.x = WIDTH;  self.vx *= -0.5
        if self.y > HEIGHT:   self.y = HEIGHT; self.vy *= -0.6; self.vx *= 0.8
        if self.y < 0:        self.y = 0;      self.vy *= -0.3

    def draw(self, surf, bloom):
        alpha = max(0, min(255, int(255 * (1 - self.age / self.lifetime))))
        color = color_for(self.ptype, self.age, self.lifetime, self.extra)
        r = max(1, int(self.size * (1 - self.age / self.lifetime * 0.6)))
        pygame.draw.circle(bloom,  (*color, min(alpha, 160)), (int(self.x), int(self.y)), r+2)
        pygame.draw.circle(surf,   color,                     (int(self.x), int(self.y)), max(1, r-1))


def make_particle(x, y, vx, vy, ptype):
    _, gs, drag, (slo, shi), lt = TYPES[ptype]
    return Particle(
        x=x, y=y, vx=vx, vy=vy, age=0,
        lifetime=lt + random.randint(-20, 20),
        size=random.uniform(slo, shi), ptype=ptype,
        extra=random.uniform(0, 360) if ptype in (4, 5) else 0.0,
        drag=drag + random.uniform(-0.003, 0.003), gscale=gs,
    )

def spawn_burst(particles, x, y, ptype, n=60, speed=12.0):
    for _ in range(n):
        a = random.uniform(0, math.tau); spd = random.uniform(0, speed)
        particles.append(make_particle(x + random.uniform(-4,4), y + random.uniform(-4,4),
                                       math.cos(a)*spd, math.sin(a)*spd, ptype))

def spawn_stream(particles, x, y, ptype, brush=20):
    for _ in range(6):
        a = random.uniform(0, math.tau); spd = random.uniform(0, 2.5)
        ox = random.uniform(-brush/2, brush/2); oy = random.uniform(-brush/2, brush/2)
        vy_bias = -1.5 if ptype == 1 else 0
        particles.append(make_particle(x+ox, y+oy, math.cos(a)*spd, math.sin(a)*spd+vy_bias, ptype))


TYPE_ICONS = {
    1: "FIRE", 2: "SPARK", 3: "SNOW", 4: "PLASMA", 5: "CONFETTI"
}

def draw_icon(surf, ptype, cx, cy, size, selected):
    """Draw a recognisable icon for each particle type."""
    c1 = color_for(ptype, 0,   200, 0)
    c2 = color_for(ptype, 100, 200, 120)

    if ptype == 1:  # Fire: stacked triangles
        pts = [(cx, cy-size//2), (cx-size//2, cy+size//2), (cx+size//2, cy+size//2)]
        pygame.draw.polygon(surf, c2, pts)
        pts2 = [(cx, cy-size//4), (cx-size//4, cy+size//4), (cx+size//4, cy+size//4)]
        pygame.draw.polygon(surf, c1, pts2)

    elif ptype == 2:  # Spark: star/cross
        for angle in range(0, 360, 45):
            rad = math.radians(angle)
            ex = int(cx + math.cos(rad) * size//2)
            ey = int(cy + math.sin(rad) * size//2)
            pygame.draw.line(surf, c1, (cx, cy), (ex, ey), 2)
        pygame.draw.circle(surf, (255,255,220), (cx,cy), size//6)

    elif ptype == 3:  # Snow: snowflake
        for angle in range(0, 360, 60):
            rad = math.radians(angle)
            ex = int(cx + math.cos(rad) * size//2)
            ey = int(cy + math.sin(rad) * size//2)
            pygame.draw.line(surf, c1, (cx, cy), (ex, ey), 2)
            for br in [-30, 30]:
                brad = math.radians(angle + br)
                bx = int(cx + math.cos(rad)*size//3 + math.cos(brad)*size//5)
                by = int(cy + math.sin(rad)*size//3 + math.sin(brad)*size//5)
                pygame.draw.line(surf, c1,
                    (int(cx+math.cos(rad)*size//3), int(cy+math.sin(rad)*size//3)),
                    (bx, by), 1)
        pygame.draw.circle(surf, c1, (cx,cy), size//8)

    elif ptype == 4:  # Plasma: concentric rings
        for k in range(3):
            col = color_for(4, k*60, 200, k*120)
            pygame.draw.circle(surf, col, (cx,cy), size//2 - k*size//6, 2)
        pygame.draw.circle(surf, (255,255,255), (cx,cy), size//8)

    elif ptype == 5:  # Confetti: small coloured rects
        for k in range(5):
            ang = math.radians(k * 72)
            rx = int(cx + math.cos(ang) * size//3)
            ry = int(cy + math.sin(ang) * size//3)
            col = color_for(5, 0, 200, k*72)
            pygame.draw.rect(surf, col, (rx-3, ry-3, 6, 6))

    # Selection ring
    ring_col = (255, 255, 255) if selected else (60, 60, 80)
    pygame.draw.circle(surf, ring_col, (cx, cy), size//2 + 4, 2 if selected else 1)


def draw_ui(surf, ptype, gravity_on, count, brush):
    PX, PY = 14, 14
    PW, PH = 220, HEIGHT - 28

    panel = pygame.Surface((PW, PH), pygame.SRCALPHA)
    panel.fill((8, 8, 20, 190))
    surf.blit(panel, (PX, PY))
    pygame.draw.rect(surf, (40, 40, 70), (PX, PY, PW, PH), 1)

    cx = PX + PW // 2
    y  = PY + 18

    pygame.draw.rect(surf, (30, 30, 60), (PX+1, PY+1, PW-2, 28))
    for dx in [-14,-7,0,7,14]:
        pygame.draw.circle(surf, (120,160,255), (cx+dx, PY+15), 3)

    y += 30

    g_color = (60, 220, 100) if gravity_on else (220, 70, 70)
    pygame.draw.rect(surf, (20,20,40), (PX+10, y, PW-20, 36), border_radius=6)
    pygame.draw.rect(surf, g_color,   (PX+10, y, PW-20, 36), 2, border_radius=6)
    arrow_x = PX + 20
    if gravity_on:
        pygame.draw.line(surf, g_color, (arrow_x, y+8), (arrow_x, y+26), 3)
        pygame.draw.line(surf, g_color, (arrow_x, y+26), (arrow_x-6, y+18), 3)
        pygame.draw.line(surf, g_color, (arrow_x, y+26), (arrow_x+6, y+18), 3)
    else:
        pygame.draw.line(surf, g_color, (arrow_x-6, y+17), (arrow_x+6, y+17), 3)
    for k, (dx2,dy2) in enumerate([(-6,-6),(0,-8),(6,-6),(8,0),(8,6),(6,8),(0,8)]):
        pygame.draw.circle(surf, g_color, (cx+20+dx2, y+17+dy2), 1)
    y += 46

    label_color = (160, 160, 200)
    pygame.draw.circle(surf, (100,180,255), (PX+18, y+8), 5)
    pygame.draw.circle(surf, (100,180,255), (PX+28, y+5), 3)
    pygame.draw.circle(surf, (100,180,255), (PX+28, y+11), 3)

    bar_x, bar_y = PX+10, y+20
    bar_w = PW - 20
    bar_h = 14
    fill = int(bar_w * min(count, MAX_PARTICLES) / MAX_PARTICLES)
    fill_color = (
        int(60 + 195 * fill/bar_w),
        int(180 - 100 * fill/bar_w),
        255
    )
    pygame.draw.rect(surf, (25, 25, 50),    (bar_x, bar_y, bar_w, bar_h), border_radius=7)
    if fill > 0:
        pygame.draw.rect(surf, fill_color,  (bar_x, bar_y, fill,  bar_h), border_radius=7)
    pygame.draw.rect(surf, (60, 60, 100),   (bar_x, bar_y, bar_w, bar_h), 1, border_radius=7)

    for k in range(1, 4):
        tx = bar_x + bar_w * k // 4
        pygame.draw.line(surf, (50,50,80), (tx, bar_y+bar_h+1), (tx, bar_y+bar_h+5), 1)
    y += 44

    pygame.draw.circle(surf, (40,40,70), (PX+18, y+18), 14)
    vis_r = max(3, min(13, brush * 13 // 120))
    pygame.draw.circle(surf, (160, 160, 255), (PX+18, y+18), vis_r, 2)
    for k in range(3):
        pygame.draw.line(surf, (80,80,130),
            (PX+36, y+10+k*8), (PX+36+10, y+10+k*8), 2)
    y += 44

    pygame.draw.line(surf, (40,40,70), (PX+10, y), (PX+PW-10, y), 1)
    y += 12

    ICON_SIZE = 36
    for i in range(1, 6):
        selected = (i == ptype)
        bg_col = (25, 25, 50) if selected else (15, 15, 30)
        pygame.draw.rect(surf, bg_col, (PX+10, y, PW-20, ICON_SIZE+16), border_radius=6)
        draw_icon(surf, i, PX+30, y + ICON_SIZE//2 + 8, ICON_SIZE, selected)

        name = ["FIRE","SPARK","SNOW","PLASMA","CONFETTI"][i-1]
        pip_col = color_for(i, 0, 200, 0)
        for k in range(len(name)):
            pygame.draw.rect(surf, pip_col,
                (PX+54 + k*8, y + ICON_SIZE//2 + 2, 6, 6), border_radius=2)

        num_col = (200,200,255) if selected else (80,80,120)
        pygame.draw.circle(surf, num_col, (PX+PW-20, y+ICON_SIZE//2+8), 10,
                           0 if selected else 1)
        digit_dots = {
            1: [(0,-3),(0,-1),(0,1),(0,3)],
            2: [(-2,-3),(0,-3),(2,-3),(2,-1),(0,0),(-2,1),(-2,3),(0,3),(2,3)],
            3: [(-2,-3),(0,-3),(2,-3),(2,-1),(0,0),(2,1),(2,3),(0,3),(-2,3)],
            4: [(-2,-3),(-2,-1),(-2,0),(0,0),(2,-3),(2,-1),(2,0),(2,1),(2,3)],
            5: [(2,-3),(0,-3),(-2,-3),(-2,-1),(0,0),(2,1),(2,3),(0,3),(-2,3)],
        }
        dc = (20,20,50) if selected else num_col
        for dx2,dy2 in digit_dots.get(i,[]):
            pygame.draw.circle(surf, dc, (PX+PW-20+dx2, y+ICON_SIZE//2+8+dy2), 1)

        y += ICON_SIZE + 20


def main():
    pygame.init()

    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Particle Simulator")
    clock  = pygame.time.Clock()

    bg    = pygame.Surface((WIDTH, HEIGHT))
    bg.fill((8, 8, 16))
    bloom = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

    particles: List[Particle] = []
    ptype      = 1
    gravity_on = True
    brush      = 20
    grav_well  = None

    print("Particle Simulator running — controls in the top-left panel.")

    running = True
    while running:
        mx, my = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif event.key == pygame.K_g:
                    gravity_on = not gravity_on
                elif event.key == pygame.K_c:
                    particles.clear()
                elif event.key == pygame.K_SPACE:
                    if len(particles) < MAX_PARTICLES:
                        spawn_burst(particles, mx, my, ptype)
                elif event.key in (pygame.K_1,pygame.K_2,pygame.K_3,pygame.K_4,pygame.K_5):
                    ptype = int(event.unicode)
            elif event.type == pygame.MOUSEWHEEL:
                brush = max(5, min(120, brush + event.y * 5))

        btns = pygame.mouse.get_pressed()
        if btns[0] and len(particles) < MAX_PARTICLES:
            spawn_stream(particles, mx, my, ptype, brush)
        grav_well = (mx, my) if btns[2] else None

        particles = [p for p in particles if p.alive]
        for p in particles:
            p.update(gravity_on, grav_well)

        screen.blit(bg, (0, 0))
        trail = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        trail.fill((8, 8, 16, 28))
        screen.blit(trail, (0, 0))

        bloom.fill((0, 0, 0, 0))
        for p in particles:
            p.draw(screen, bloom)

        small = pygame.transform.smoothscale(bloom, (WIDTH//4, HEIGHT//4))
        big   = pygame.transform.smoothscale(small, (WIDTH, HEIGHT))
        screen.blit(big,   (0,0), special_flags=pygame.BLEND_RGBA_ADD)
        screen.blit(bloom, (0,0), special_flags=pygame.BLEND_RGBA_ADD)

        pygame.draw.circle(screen, (80,80,120), (mx,my), brush//2, 1)
        if btns[2]:
            pygame.draw.circle(screen, (255,120,60), (mx,my), 12, 2)

        draw_ui(screen, ptype, gravity_on, len(particles), brush)

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
