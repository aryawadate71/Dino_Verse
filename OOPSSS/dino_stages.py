"""
Dino Stages v6 - rendering and input layer (Pygame) over the C++ core.
Supports 1-Player and 2-Player Local Competitive Survival modes.
"""
import math
import os
import random
import sys
import pygame

try:
    import dino_core as core
except ImportError as exc:
    sys.exit(
        "Could not import the compiled C++ module 'dino_core'.\n"
        "Build it first with:  python setup_2.py build_ext --inplace\n"
        f"({exc})"
    )

W, H = core.W, core.H
GROUND_Y = core.GROUND_Y
FLY_FLOOR = core.FLY_FLOOR
FPS = 60

STAGE_NAMES = ("STAGE 1: DESERT RUN", "STAGE 2: SKY FLIGHT", "STAGE 3: DEEP DIVE")
STAGE_HINTS = (
    "P1: W/SPACE  |  P2: UP",
    "P1: W/SPACE Flap  |  P2: UP Flap  |  Avoid floor!",
    "P1: W/S Swim  |  P2: UP/DOWN Swim",
)
STAGE_HINTS_1P = (
    "SPACE / UP to jump, DOWN to fast-fall",
    "SPACE / UP to flap  -  don't touch the floor!",
    "UP / SPACE to swim up, DOWN to dive",
)

# Palette
C_DINO_P1 = (46, 125, 70)
C_DINO_P1_DARK = (30, 88, 48)
C_DINO_P2 = (224, 130, 32)
C_DINO_P2_DARK = (165, 85, 15)

C_CACTUS = (38, 115, 58)
C_CACTUS_DARK = (24, 78, 38)
C_CLOUD = (72, 82, 98)
C_CLOUD_DARK = (46, 54, 68)
C_SEAWEED = (26, 130, 96)
C_SEAWEED_DARK = (16, 86, 62)

HS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dino_highscore.json")


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))


# ---------------------------------------------------------------------------
# Sprite drawing
# ---------------------------------------------------------------------------
def draw_dino(surf, player, stage, time, primary_col=C_DINO_P1, dark_col=C_DINO_P1_DARK, label=None, font=None):
    if not player.alive:
        return

    x, y, w, h = player.rect
    cx, cy = x + w // 2, y + h // 2
    tilt = 0.0
    if stage == 1:
        tilt = max(-35, min(35, -player.vy * 0.06))
    elif stage == 2:
        tilt = max(-25, min(25, -player.vy * 0.07))

    sprite = pygame.Surface((w + 26, h + 20), pygame.SRCALPHA)
    ox, oy = 13, 10

    # Tail
    pygame.draw.polygon(
        sprite, dark_col, [(ox + 4, oy + 24), (ox - 10, oy + 18), (ox + 4, oy + 32)]
    )
    # Body
    pygame.draw.ellipse(sprite, primary_col, (ox + 4, oy + 14, 26, 22))
    # Belly
    pygame.draw.ellipse(sprite, (195, 225, 195), (ox + 12, oy + 19, 14, 14))
    # Head
    pygame.draw.rect(sprite, primary_col, (ox + 18, oy + 2, 20, 17), border_radius=5)
    # Snout highlight & eye
    pygame.draw.circle(sprite, (255, 255, 255), (ox + 31, oy + 8), 3)
    pygame.draw.circle(sprite, (20, 20, 20), (ox + 32, oy + 8), 2)
    # Tiny arm
    pygame.draw.line(sprite, dark_col, (ox + 26, oy + 22), (ox + 33, oy + 25), 3)

    if stage == 0:
        stride = math.sin(player.anim * 10) * 5 if player.on_ground else 3
        pygame.draw.line(sprite, dark_col, (ox + 13, oy + 33), (ox + 13 + stride, oy + 43), 4)
        pygame.draw.line(sprite, dark_col, (ox + 22, oy + 33), (ox + 22 - stride, oy + 43), 4)
    elif stage == 1:
        flap = math.sin(time * 22) * 10
        pygame.draw.polygon(
            sprite,
            (255, 248, 220),
            [(ox + 16, oy + 20), (ox + 2, oy + 12 - flap), (ox + 24, oy + 14)],
        )
        pygame.draw.line(sprite, dark_col, (ox + 14, oy + 33), (ox + 9, oy + 40), 3)
        pygame.draw.line(sprite, dark_col, (ox + 21, oy + 33), (ox + 16, oy + 40), 3)
    else:
        kick = math.sin(time * 14) * 5
        pygame.draw.line(sprite, dark_col, (ox + 12, oy + 32), (ox + 4, oy + 38 + kick), 4)
        pygame.draw.line(sprite, dark_col, (ox + 20, oy + 32), (ox + 12, oy + 40 - kick), 4)
        pygame.draw.circle(sprite, (210, 245, 255), (ox + 30, oy + 9), 11, 2)

    rotated = pygame.transform.rotate(sprite, tilt)
    surf.blit(rotated, rotated.get_rect(center=(cx, cy)))

    if label and font:
        tag = font.render(label, True, (255, 255, 255))
        tag_bg = pygame.Surface((tag.get_width() + 8, tag.get_height() + 2), pygame.SRCALPHA)
        tag_bg.fill((*dark_col, 210))
        bx = cx - tag_bg.get_width() // 2
        by = max(4, y - 20)
        surf.blit(tag_bg, (bx, by))
        surf.blit(tag, (bx + 4, by + 1))


def draw_obstacle(surf, ob, time):
    x, y, w, h = ob.rect
    if ob.kind == "cactus":
        trunk_w = max(8, w // 3)
        tx = x + (w - trunk_w) // 2
        pygame.draw.rect(surf, C_CACTUS, (tx, y, trunk_w, h), border_radius=4)
        pygame.draw.rect(surf, C_CACTUS_DARK, (tx, y, trunk_w, h), 2, border_radius=4)
        arm_y = y + h // 3
        pygame.draw.rect(surf, C_CACTUS, (x, arm_y, tx - x + 2, 7), border_radius=3)
        pygame.draw.rect(surf, C_CACTUS, (x, arm_y - 10, 7, 14), border_radius=3)
        pygame.draw.rect(surf, C_CACTUS, (tx + trunk_w - 2, arm_y + 5, x + w - (tx + trunk_w) + 2, 7), border_radius=3)
        pygame.draw.rect(surf, C_CACTUS, (x + w - 7, arm_y - 5, 7, 14), border_radius=3)
    elif ob.kind == "storm":
        for dx, dy, r in ((18, 30, 18), (36, 20, 22), (56, 24, 20), (w - 18, 32, 16)):
            pygame.draw.circle(surf, C_CLOUD_DARK, (x + dx, y + dy + 3), r)
            pygame.draw.circle(surf, C_CLOUD, (x + dx, y + dy), r)
        if int(time * 7 + x) % 19 == 0:
            bx = x + w // 2
            pygame.draw.lines(
                surf,
                (255, 235, 90),
                False,
                [(bx, y + h - 4), (bx - 6, y + h + 10), (bx + 3, y + h + 10), (bx - 4, y + h + 24)],
                2,
            )
    else:  # seaweed
        segments = max(3, h // 18)
        seg_h = h / segments
        for i in range(segments):
            sway = math.sin(time * 3.5 + i * 0.9 + x * 0.05) * 4
            sy = y + i * seg_h
            r = pygame.Rect(int(x + sway), int(sy), w, int(seg_h) + 2)
            pygame.draw.rect(surf, C_SEAWEED, r, border_radius=6)
            pygame.draw.rect(surf, C_SEAWEED_DARK, r, 2, border_radius=6)


# ---------------------------------------------------------------------------
# Background
# ---------------------------------------------------------------------------
class Background:
    def __init__(self):
        rng = random.Random(42)
        self.scroll = 0.0
        self.clouds = [(rng.randint(0, W), rng.randint(25, 140), rng.uniform(0.6, 1.2)) for _ in range(6)]
        self.dunes = [(i * 220, rng.randint(25, 55)) for i in range(6)]
        self.bubbles = [(rng.randint(0, W), rng.randint(0, H), rng.randint(2, 6), rng.uniform(20, 55)) for _ in range(22)]
        self.bg_clouds = [(rng.randint(0, W), rng.randint(20, H - 60), rng.uniform(0.5, 1.3)) for _ in range(10)]

    def update(self, dt, speed):
        self.scroll += speed * dt
        self.bubbles = [
            ((bx - speed * 0.25 * dt) % W, (by - bspd * dt) % H, br, bspd)
            for bx, by, br, bspd in self.bubbles
        ]

    def draw(self, surf, stage, time, fly_grace):
        if stage == 0:
            surf.fill((242, 234, 214))
            pygame.draw.circle(surf, (255, 214, 120), (670, 75), 34)
            for cx, cy, sc in self.clouds:
                px = int((cx - self.scroll * 0.15) % (W + 140)) - 70
                for dx, dy, r in ((0, 8, 16), (18, 2, 20), (38, 6, 16)):
                    pygame.draw.circle(surf, (255, 252, 245), (px + int(dx * sc), cy + dy), int(r * sc))
            for dx, dh in self.dunes:
                px = int((dx - self.scroll * 0.35) % (W + 260)) - 130
                pygame.draw.polygon(surf, (226, 210, 178), [(px - 110, GROUND_Y), (px, GROUND_Y - dh), (px + 110, GROUND_Y)])
            pygame.draw.rect(surf, (214, 194, 156), (0, GROUND_Y, W, H - GROUND_Y))
            pygame.draw.line(surf, (150, 130, 96), (0, GROUND_Y), (W, GROUND_Y), 3)
            for i in range(28):
                px = int((i * 37 - self.scroll) % W)
                pygame.draw.line(surf, (176, 156, 120), (px, GROUND_Y + 10 + (i % 3) * 14), (px + 10, GROUND_Y + 10 + (i % 3) * 14), 2)

        elif stage == 1:
            for row in range(0, H, 4):
                col = lerp_color((92, 164, 232), (206, 232, 252), row / H)
                pygame.draw.rect(surf, col, (0, row, W, 4))
            for cx, cy, sc in self.bg_clouds:
                px = int((cx - self.scroll * 0.45 * sc) % (W + 180)) - 90
                for dx, dy, r in ((0, 10, 18), (22, 2, 24), (48, 8, 18)):
                    pygame.draw.circle(surf, (245, 250, 255), (px + int(dx * sc), cy + dy), int(r * sc))
            pulse = 0.5 + 0.5 * math.sin(time * 8)
            floor_col = lerp_color((210, 60, 50), (255, 130, 70), pulse) if fly_grace <= 0 else (180, 180, 190)
            pygame.draw.rect(surf, floor_col, (0, FLY_FLOOR, W, H - FLY_FLOOR))
            for x in range(-20, W + 20, 28):
                off = int((self.scroll * 0.8) % 28)
                pygame.draw.line(surf, (255, 235, 120), (x - off, FLY_FLOOR + 2), (x - off + 12, H), 3)

        else:
            for row in range(0, H, 4):
                col = lerp_color((24, 118, 168), (8, 46, 86), row / H)
                pygame.draw.rect(surf, col, (0, row, W, 4))
            for i in range(7):
                rx = int((i * 150 - self.scroll * 0.12) % (W + 160)) - 80
                ray = pygame.Surface((90, H), pygame.SRCALPHA)
                pygame.draw.polygon(ray, (180, 235, 255, 22), [(20, 0), (60, 0), (90, H), (0, H)])
                surf.blit(ray, (rx, 0))
            for bx, by, br, _ in self.bubbles:
                pygame.draw.circle(surf, (175, 230, 255), (int(bx), int(by)), br, 1)
            pygame.draw.rect(surf, (14, 58, 74), (0, H - 10, W, 10))


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Dino Stages (2P Edition)")
    clock = pygame.time.Clock()

    font_big = pygame.font.SysFont("arial", 36, bold=True)
    font_med = pygame.font.SysFont("arial", 22, bold=True)
    font_sm = pygame.font.SysFont("arial", 16)
    font_tag = pygame.font.SysFont("arial", 12, bold=True)

    game = core.Game(HS_PATH)
    bg = Background()

    while True:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)

        p1_press = False
        p2_press = False

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    return
                if event.key in (pygame.K_TAB, pygame.K_m) and game.state in ("start", "gameover"):
                    game.set_two_player(not game.two_player)

                if game.two_player:
                    if event.key in (pygame.K_w, pygame.K_SPACE):
                        p1_press = True
                    if event.key == pygame.K_UP:
                        p2_press = True
                else:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        p1_press = True

        keys = pygame.key.get_pressed()
        if game.two_player:
            p1_up = keys[pygame.K_w] or keys[pygame.K_SPACE]
            p1_down = keys[pygame.K_s]
            p2_up = keys[pygame.K_UP]
            p2_down = keys[pygame.K_DOWN]
        else:
            p1_up = keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w]
            p1_down = keys[pygame.K_DOWN] or keys[pygame.K_s]
            p2_up = False
            p2_down = False

        game.update_2p(dt, p1_press, p1_up, p1_down, p2_press, p2_up, p2_down)

        if game.state in ("start", "playing"):
            bg.update(dt, game.speed)

        # ---- Draw ----
        bg.draw(screen, game.stage, game.time, game.fly_grace)
        for ob in game.obstacles:
            draw_obstacle(screen, ob, game.time)

        if game.two_player:
            draw_dino(screen, game.player, game.stage, game.time, C_DINO_P1, C_DINO_P1_DARK, "P1", font_tag)
            draw_dino(screen, game.player2, game.stage, game.time, C_DINO_P2, C_DINO_P2_DARK, "P2", font_tag)
        else:
            draw_dino(screen, game.player, game.stage, game.time)

        # HUD
        hud_col = (245, 250, 255) if game.stage == 2 else (40, 45, 55)
        score_txt = font_med.render(
            f"HI {game.high_score:05d}   {int(game.score):05d}   LV {game.level}", True, hud_col
        )
        screen.blit(score_txt, (W - score_txt.get_width() - 18, 14))

        mode_badge = "2P LOCAL" if game.two_player else "1P SOLO"
        stage_lbl = font_sm.render(f"{STAGE_NAMES[game.stage]}  [{mode_badge}]", True, hud_col)
        screen.blit(stage_lbl, (18, 16))

        if game.two_player and game.state == "playing":
            p1_stat = "ALIVE" if game.player.alive else f"KO ({game.player.final_score})"
            p2_stat = "ALIVE" if game.player2.alive else f"KO ({game.player2.final_score})"
            p1_hud = font_sm.render(f"P1: {p1_stat}", True, C_DINO_P1_DARK if game.stage != 2 else (140, 240, 160))
            p2_hud = font_sm.render(f"P2: {p2_stat}", True, C_DINO_P2_DARK if game.stage != 2 else (255, 200, 110))
            screen.blit(p1_hud, (18, 38))
            screen.blit(p2_hud, (140, 38))

        # Stage banner
        if game.state == "playing" and game.banner_timer > 0:
            alpha = int(min(1.0, game.banner_timer / 0.5) * 210)
            banner = pygame.Surface((460, 62), pygame.SRCALPHA)
            banner.fill((20, 26, 36, alpha))
            t1 = font_med.render(STAGE_NAMES[game.stage], True, (255, 255, 255))
            hints = STAGE_HINTS if game.two_player else STAGE_HINTS_1P
            t2 = font_sm.render(hints[game.stage], True, (205, 225, 245))
            banner.blit(t1, (230 - t1.get_width() // 2, 8))
            banner.blit(t2, (230 - t2.get_width() // 2, 36))
            screen.blit(banner, (W // 2 - 230, 64))

        # Overlays
        if game.state == "start":
            overlay = pygame.Surface((500, 175), pygame.SRCALPHA)
            overlay.fill((20, 26, 36, 205))
            t1 = font_big.render("DINO STAGES", True, (255, 255, 255))
            t2 = font_sm.render("Run  ->  Fly  ->  Swim  (cycles every 800 pts)", True, (205, 225, 245))
            mode_str = "Mode: 2 PLAYERS (Press TAB or M to switch)" if game.two_player else "Mode: 1 PLAYER (Press TAB or M to switch)"
            t3 = font_med.render(mode_str, True, (255, 225, 110))
            ctrl_str = "P1: W / SPACE / S   |   P2: UP / DOWN" if game.two_player else "Press SPACE or UP to start"
            t4 = font_sm.render(ctrl_str, True, (180, 245, 195))

            overlay.blit(t1, (250 - t1.get_width() // 2, 16))
            overlay.blit(t2, (250 - t2.get_width() // 2, 62))
            overlay.blit(t3, (250 - t3.get_width() // 2, 96))
            overlay.blit(t4, (250 - t4.get_width() // 2, 134))
            screen.blit(overlay, (W // 2 - 250, H // 2 - 88))

        elif game.state == "gameover":
            overlay = pygame.Surface((460, 175), pygame.SRCALPHA)
            overlay.fill((20, 26, 36, 215))
            t1 = font_big.render("GAME OVER", True, (255, 110, 100))
            overlay.blit(t1, (230 - t1.get_width() // 2, 14))

            if game.two_player:
                if game.winner == 1:
                    res = f"PLAYER 1 WINS!  ({game.player.final_score} vs {game.player2.final_score})"
                    res_col = (140, 245, 165)
                elif game.winner == 2:
                    res = f"PLAYER 2 WINS!  ({game.player2.final_score} vs {game.player.final_score})"
                    res_col = (255, 200, 110)
                else:
                    res = f"TIE GAME!  ({int(game.score)} pts)"
                    res_col = (255, 230, 120)
                t2 = font_med.render(res, True, res_col)
            else:
                rec = "  -  NEW RECORD!" if game.new_record else ""
                t2 = font_med.render(f"Score: {int(game.score)}{rec}", True, (255, 230, 120))

            t3 = font_sm.render("Press SPACE / UP to play again", True, (220, 230, 240))
            t4 = font_sm.render("Press TAB or M to toggle 1P / 2P", True, (180, 205, 230))
            overlay.blit(t2, (230 - t2.get_width() // 2, 64))
            overlay.blit(t3, (230 - t3.get_width() // 2, 104))
            overlay.blit(t4, (230 - t4.get_width() // 2, 134))
            screen.blit(overlay, (W // 2 - 230, H // 2 - 88))

        pygame.display.flip()


if __name__ == "__main__":
    main()