"""Cat brains: pure-Python behaviour + physics (no Qt in here).

Every behaviour is a generator that is advanced once per frame, so long
sequences ("sit down -> fall asleep -> wake up -> stretch") read like a script.
"""
import math
import random
import traceback

def clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Game:
    """Shared state for a game of tag between two cats."""

    def __init__(self, a, b, runner, deadline):
        self.cats = (a, b)
        self.runner = runner
        self.rounds = 5
        self.deadline = deadline
        self.freeze = 0.0
        self.active = True

    def other(self, c):
        return self.cats[1] if c is self.cats[0] else self.cats[0]


class Cat:
    errors = 0

    def __init__(self, world, name, frames, x, cfg):
        self.world, self.name, self.cfg = world, name, cfg
        self.x, self.vx, self.vy, self.vx_target = float(x), 0.0, 0.0, 0.0
        self.face, self.air, self.posture = 1, False, "stand"
        self.clock = 0.0
        self.can_interrupt, self.carried, self.hit_wall = True, False, False
        self.game, self.friend, self.win = None, None, None
        self.chase_cooldown = 8 + random.random() * 25
        self.social_cd = 10 + random.random() * 20
        self.hop_cd = 0.0
        self.sleepy = random.random() * 0.5
        self.hearts, self.clicks, self.track = [], [], []
        self.last_goal = None
        self._key = None
        self.anim, self.seq, self.cycle = "idle", [("idle", 0)], [("idle", 0)]
        self.fps, self.mode, self.t, self.done, self.ref = 1.0, "loop", 0.0, False, ("idle", 0)
        self.set_frames(frames)
        self.y = world.floor_at(self.x)
        self.set_anim("idle")
        self.gen = self.brain()

    # ------------------------------------------------------------ setup
    def set_frames(self, frames):
        self.frames = frames
        r0 = self.cfg["idle"][0][0]
        f0 = frames[r0[0]][r0[1]]
        self.w0, self.h = f0.w, f0.ay
        s = self.world.scale / 0.8
        self.walk, self.run = 62 * s, 300 * s
        self.accel, self.g = 750 * s, 2600 * s
        allf = [frames[row][i] for seq, _, _ in self.cfg.values() for row, i in seq]
        half = max(max(f.ax, f.w - f.ax) for f in allf)
        self.W = int(2 * half) + 8
        self.above = int(max(f.ay for f in allf)) + 40
        self.below = int(max(f.h - f.ay for f in allf)) + 4
        self.H = self.above + self.below
        self._key = None

    @property
    def frame(self):
        return self.frames[self.ref[0]][self.ref[1]]

    # -------------------------------------------------------- animation
    def set_anim(self, name, fps=None, mode=None):
        seq, d_fps, d_mode = self.cfg[name]
        self.fps = fps or d_fps
        if name == self.anim and mode is None and self._key == name:
            return
        self._key = name
        self.anim, self.seq, self.mode = name, list(seq), mode or d_mode
        self.cycle = self.seq + self.seq[-2:0:-1] if len(self.seq) > 2 else self.seq
        self.t, self.done = 0.0, False
        self.ref = self.seq[0]

    def advance(self, dt):
        fps = self.fps
        if self.anim in ("walk", "run"):
            ref = self.walk if self.anim == "walk" else self.run
            fps *= clamp(abs(self.vx) / ref, 0.35, 1.5)
        self.t += dt * fps
        seq = self.cycle if self.mode == "pingpong" else self.seq
        i = int(self.t)
        if self.mode == "once":
            if i >= len(seq):
                self.done, i = True, len(seq) - 1
        else:
            i %= len(seq)
        self.ref = seq[i]

    # ------------------------------------------------------------- tick
    def tick(self, dt):
        self.clock += dt
        if self.posture != "sleep":
            self.sleepy = min(1.5, self.sleepy + dt / 200)
        self.step()
        self.physics(dt)
        self.advance(dt)
        for h in self.hearts:
            h["age"] += dt
            if h["age"] > 0:
                h["y"] -= 34 * dt
        self.hearts = [h for h in self.hearts if h["age"] < h["life"]]
        self.maybe_chase(dt)

    def step(self):
        if self.gen is None:
            return
        try:
            next(self.gen)
        except StopIteration:
            self.can_interrupt = True
            self.gen = self.brain()
        except Exception:
            Cat.errors += 1
            traceback.print_exc()
            self.game, self.can_interrupt = None, True
            self.gen = self.brain()

    def physics(self, dt):
        if self.carried:
            return
        left, right = self.world.bounds()
        floor = self.world.floor_at(self.x)
        if self.air:
            self.vy += self.g * dt
            self.x += self.vx * dt
            self.y += self.vy * dt
            if self.vy > 0 and self.y >= floor:
                self.y, self.vy, self.air = floor, 0.0, False
                self.vx *= 0.25
                self.vx_target = 0.0
        else:
            a = self.accel * dt
            self.vx += clamp(self.vx_target - self.vx, -a, a)
            self.x += self.vx * dt
            self.y = floor
        hw = self.w0 * 0.5
        self.hit_wall = False
        if self.x < left + hw:
            self.x, self.hit_wall = left + hw, True
            self.vx = max(self.vx, 0)
        elif self.x > right - hw:
            self.x, self.hit_wall = right - hw, True
            self.vx = min(self.vx, 0)
        if abs(self.vx) > 12:
            self.face = 1 if self.vx > 0 else -1

    def maybe_chase(self, dt):
        w = self.world
        if (w.chase_enabled and self.can_interrupt and not self.carried
                and self.clock > self.chase_cooldown and w.cursor_energy > 350
                and abs(w.cursor[0] - self.x) < 900 and random.random() < dt * 0.5):
            self.interrupt(self.g_chase())

    # --------------------------------------------------- external events
    def interrupt(self, gen):
        if self.gen is not None:
            try:
                self.gen.close()
            except Exception:
                pass
        if self.game:
            self.game.active = False
            self.game = None
        self.vx_target = 0.0
        self.can_interrupt = False
        self.gen = gen

    def on_click(self):
        self.clicks = [t for t in self.clicks if self.clock - t < 1.8] + [self.clock]
        zoom = len(self.clicks) >= 4
        if zoom:
            self.clicks = []
        self.interrupt(self.g_click(zoom))

    def begin_carry(self, gx, gy):
        self.interrupt(None)
        self.carried, self.air = True, False
        self.vx = self.vy = self.vx_target = 0.0
        self.posture = "stand"
        self.off = (self.x - gx, self.y - gy)
        self.track = [(self.clock, self.x, self.y)]
        self.set_anim("carried")

    def carry_to(self, gx, gy):
        self.x = gx + self.off[0]
        self.y = min(gy + self.off[1], self.world.floor_at(self.x))
        self.track = (self.track + [(self.clock, self.x, self.y)])[-6:]
        self.advance(0)

    def end_carry(self):
        self.carried = False
        vx = vy = 0.0
        if len(self.track) >= 2:
            t0, x0, y0 = self.track[0]
            t1, x1, y1 = self.track[-1]
            if t1 - t0 > 0.01:
                vx = clamp((x1 - x0) / (t1 - t0) * 0.6, -1100 * self.s_(), 1100 * self.s_())
                vy = min(0.0, clamp((y1 - y0) / (t1 - t0) * 0.6, -1100 * self.s_(), 0))
        self.vx, self.vy = vx, vy
        self.air = self.y < self.world.floor_at(self.x) - 1
        self.interrupt(self.g_fall())

    def s_(self):
        return self.world.scale / 0.8

    def add_hearts(self, n):
        for i in range(n):
            self.hearts.append(dict(
                x=self.W / 2 + random.uniform(-26, 26),
                y=max(6.0, self.above - self.h - 6 - random.uniform(0, 12)),
                age=-0.14 * i, life=1.4))

    # ---------------------------------------------------------- helpers
    def face_toward(self, x):
        self.face = 1 if x >= self.x else -1

    def wait(self, secs):
        end = self.clock + secs
        while self.clock < end:
            yield

    def play_done(self):
        while not self.done:
            yield

    def halt(self):
        self.vx_target = 0.0
        n = 0
        while abs(self.vx) > 10 and not self.air and n < 90:
            n += 1
            yield
        if not self.air:
            self.vx = 0.0
        if self.anim in ("walk", "run"):
            self.set_anim("idle")

    def blocking(self, d, limit):
        for o in self.world.cats:
            if o is self or o.air or o.carried:
                continue
            ahead = (o.x - self.x) * d
            if 0 < ahead < min(limit, self.w0 * 0.7):
                return o
        return None

    def go_to(self, tx, speed, anim="walk", tol=8, timeout=20, hop=True):
        end = self.clock + timeout
        while self.clock < end:
            dx = tx - self.x
            if abs(dx) <= tol or self.hit_wall:
                break
            d = 1 if dx > 0 else -1
            if hop and not self.air and self.clock > self.hop_cd:
                o = self.blocking(d, abs(dx))
                if o is not None:
                    self.hop_cd = self.clock + 1.5
                    yield from self.jump_over(d)
                    continue
            sp = speed
            if abs(dx) < 60:
                sp = max(speed * abs(dx) / 60, self.walk * 0.35)
            self.vx_target = d * sp
            if anim == "run":
                self.set_anim("run" if abs(self.vx) > self.run * 0.55 or sp > self.run * 0.6 else "walk")
            else:
                self.set_anim(anim)
            yield

    def pick_x(self, lo, hi):
        left, right = self.world.bounds()
        m = self.w0
        for _ in range(8):
            tx = clamp(self.x + random.choice((-1, 1)) * random.uniform(lo, hi), left + m, right - m)
            if abs(tx - self.x) > lo * 0.6:
                return tx
        return random.uniform(left + m, right - m)

    # ---------------------------------------------------------- postures
    def sit_down(self):
        if self.posture != "stand":
            return
        yield from self.halt()
        self.set_anim("sit_down")
        yield from self.play_done()
        self.posture = "sit"
        self.set_anim("sit")

    def stand_up(self):
        if self.posture == "stand":
            return
        if self.posture == "sleep":
            self.set_anim("sit")
            yield from self.wait(0.6)
            self.posture = "sit"
        self.set_anim("stand_up")
        yield from self.play_done()
        self.posture = "stand"
        self.set_anim("idle")

    def sleep(self, secs):
        yield from self.sit_down()
        self.set_anim("sit")
        yield from self.wait(0.6)
        self.posture = "sleep"
        self.set_anim("sleep")
        yield from self.wait(secs)
        self.sleepy = 0.0

    def stretch(self):
        yield from self.stand_up()
        yield from self.halt()
        self.set_anim("stretch")
        yield from self.play_done()
        self.set_anim("idle")

    def blink(self):
        self.set_anim("blink")
        yield from self.play_done()
        self.set_anim("idle")

    def jump(self, height, vx=0.0, windup=True, halt=True):
        if halt and not self.air:
            yield from self.halt()
        if windup and not self.air:
            self.set_anim("jump_wind")
            yield from self.play_done()
        self.vy = -math.sqrt(2 * self.g * height)
        self.vx, self.vx_target, self.air = vx, vx, True
        while self.air:
            if self.vy < -self.g * 0.12:
                self.set_anim("jump_rise")
            elif self.vy < self.g * 0.1:
                self.set_anim("jump_peak")
            else:
                self.set_anim("jump_fall")
            yield
        self.vx_target = 0.0
        self.set_anim("jump_land")
        yield from self.play_done()
        self.set_anim("idle")

    def jump_over(self, d):
        h = self.h * 0.85
        T = 2 * math.sqrt(2 * self.g * h) / self.g
        yield from self.jump(h, d * (self.w0 * 1.7) / T)

    # ------------------------------------------------------------ brain
    def brain(self):
        while True:
            self.can_interrupt = True
            g = self.pick_goal()
            self.last_goal = g
            yield from g()
            yield

    def pick_goal(self):
        f = self.friend
        opts = [(self.g_idle, 3), (self.g_wander, 4), (self.g_run, 1.3), (self.g_sit, 1.6),
                (self.g_stretch, 1.2), (self.g_play, 1.2), (self.g_jump, 1.0),
                (self.g_nap, 0.3 + self.sleepy * 4)]
        if f and not f.carried and not f.game and self.clock > self.social_cd:
            opts.append((self.g_social, 3.0))
        weights = [w * (0.2 if g == self.last_goal else 1.0) for g, w in opts]
        return random.choices([g for g, _ in opts], weights)[0]

    def g_idle(self):
        yield from self.stand_up()
        yield from self.halt()
        self.set_anim("idle")
        end = self.clock + random.uniform(3, 7)
        nxt = self.clock + random.uniform(1, 3)
        while self.clock < end:
            if self.clock >= nxt:
                r = random.random()
                if r < 0.55:
                    yield from self.blink()
                elif r < 0.75:
                    self.face = -self.face
                else:
                    cx, cy = self.world.cursor
                    if abs(cx - self.x) < 600:
                        self.face_toward(cx)
                self.set_anim("idle")
                nxt = self.clock + random.uniform(1.5, 3.5)
            yield

    def g_wander(self):
        yield from self.stand_up()
        yield from self.go_to(self.pick_x(150, 700), self.walk, "walk")
        yield from self.halt()

    def g_run(self):
        yield from self.stand_up()
        yield from self.go_to(self.pick_x(350, 1300), self.run, "run", tol=30)
        yield from self.halt()

    def g_sit(self):
        yield from self.sit_down()
        yield from self.wait(random.uniform(5, 12))
        yield from self.stand_up()

    def g_stretch(self):
        yield from self.stretch()

    def g_play(self):
        yield from self.sit_down()
        self.set_anim("play")
        yield from self.wait(random.uniform(3, 6))
        yield from self.stand_up()

    def g_jump(self):
        yield from self.stand_up()
        left, right = self.world.bounds()
        d = random.choice((-1, 1))
        if self.x < left + 200:
            d = 1
        elif self.x > right - 200:
            d = -1
        yield from self.jump(self.h * random.uniform(0.8, 1.5), d * random.uniform(60, 220) * self.s_())

    def g_nap(self):
        yield from self.stand_up()
        self.can_interrupt = False
        yield from self.sleep(random.uniform(20, 45))
        yield from self.stand_up()
        yield from self.stretch()

    # ----------------------------------------------- cursor interaction
    def g_chase(self, max_time=30.0):
        self.can_interrupt = False
        start, mode = self.clock, "run"
        w = self.world
        while self.clock - start < max_time:
            cx, cy = w.cursor
            dx = cx - self.x
            quiet = w.cursor_idle > 3.5
            if quiet and (abs(dx) < 160 or w.cursor_idle > 6):
                break
            if mode == "run":
                if self.posture != "stand":
                    yield from self.stand_up()
                    continue
                if abs(dx) > 90:
                    d = 1 if dx > 0 else -1
                    sp = self.run if abs(dx) > 260 else self.walk * 1.7
                    self.vx_target = d * sp
                    self.set_anim("run" if sp > self.run * 0.6 else "walk")
                else:
                    self.vx_target = 0.0
                    self.face_toward(cx)
                    if abs(self.vx) < 30:
                        if cy < self.y - self.h * 1.2:
                            hgt = clamp(self.y - cy - self.h * 0.4, self.h * 0.7, self.h * 3.4)
                            T = 2 * math.sqrt(2 * self.g * hgt) / self.g
                            yield from self.jump(hgt, clamp(dx / T * 0.8, -250, 250))
                        else:
                            yield from self.halt()
                            yield from self.sit_down()
                            self.set_anim("play")
                            mode = "swat"
            else:
                self.face_toward(cx)
                if abs(dx) > 150 or cy < self.y - self.h * 1.4:
                    yield from self.stand_up()
                    mode = "run"
            yield
        self.chase_cooldown = self.clock + random.uniform(25, 60)
        yield from self.halt()

    def g_come(self, side):
        self.can_interrupt = False
        yield from self.stand_up()
        cx = self.world.cursor[0]
        yield from self.go_to(cx + side * self.w0 * 0.8, self.run, "run", tol=25)
        yield from self.halt()
        self.face_toward(cx)
        yield from self.sit_down()
        yield from self.wait(random.uniform(6, 12))
        yield from self.stand_up()

    def g_nap_now(self):
        self.can_interrupt = False
        yield from self.stand_up()
        yield from self.sleep(random.uniform(25, 50))
        yield from self.stand_up()
        yield from self.stretch()

    # --------------------------------------------------- click / drag
    def g_click(self, zoomies=False):
        self.can_interrupt = False
        cx = self.world.cursor[0]
        if zoomies:
            self.add_hearts(2)
            yield from self.stand_up()
            end = self.clock + random.uniform(3, 4.5)
            d = random.choice((-1, 1))
            while self.clock < end:
                if self.hit_wall:
                    d = -d
                self.vx_target = d * self.run * 1.15
                self.set_anim("run")
                if not self.air and random.random() < 0.012:
                    yield from self.jump(self.h * random.uniform(0.6, 1.1), d * self.run * 0.6,
                                         windup=False, halt=False)
                yield
            yield from self.halt()
            return
        self.add_hearts(3)
        if self.posture == "sleep":
            yield from self.stand_up()
            self.add_hearts(2)
            yield from self.stretch()
        elif self.posture == "sit":
            self.set_anim("play")
            yield from self.wait(0.8)
            self.add_hearts(2)
            yield from self.wait(0.8)
        else:
            self.face_toward(cx)
            yield from self.jump(self.h * 0.9)
            yield from self.sit_down()
            self.set_anim("play")
            yield from self.wait(0.9)
            self.add_hearts(2)
            yield from self.wait(0.9)
            yield from self.stand_up()

    def g_fall(self):
        self.can_interrupt = False
        self.posture = "stand"
        while self.air:
            self.set_anim("jump_fall" if self.vy > 0 else "jump_peak")
            yield
        self.vx_target = 0.0
        self.set_anim("jump_land")
        yield from self.play_done()
        self.set_anim("idle")

    # ----------------------------------------------------- cat <-> cat
    def g_social(self):
        f = self.friend
        self.social_cd = self.clock + random.uniform(25, 60)
        if f is None or f.carried or f.game:
            return
        kind = "nap" if f.posture == "sleep" else \
            random.choices(["play", "tag", "sit", "nap"], [4, 3, 2, 1.2])[0]
        yield from self.stand_up()
        side, gap = random.choice((-1, 1)), self.w0 * 1.0
        for _ in range(4):
            tx = f.x + side * gap
            fast = abs(tx - self.x) > 500
            yield from self.go_to(tx, self.run if fast else self.walk * 1.5,
                                  "run" if fast else "walk", tol=12, timeout=10)
            if abs(f.x - self.x) < gap * 1.5:
                break
        else:
            return
        yield from self.halt()
        self.face_toward(f.x)
        if f.carried or f.game:
            return
        d = random.uniform(5, 9)
        if f.posture == "sleep":
            yield from self.g_together(f, "nap", random.uniform(15, 30))
            return
        if not f.can_interrupt:
            return
        if kind == "tag":
            game = Game(self, f, self, self.world.time + 40)
            f.interrupt(f.g_tag(game))
            yield from self.g_tag(game)
        else:
            f.interrupt(f.g_together(self, kind, random.uniform(15, 30) if kind == "nap" else d))
            yield from self.g_together(f, kind, random.uniform(15, 30) if kind == "nap" else d)

    def g_together(self, partner, kind, d):
        self.can_interrupt = False
        yield from self.halt()
        self.face_toward(partner.x)
        yield from self.sit_down()
        if kind == "nap":
            yield from self.sleep(d)
            yield from self.stand_up()
            yield from self.stretch()
        else:
            self.set_anim("play" if kind == "play" else "sit")
            yield from self.wait(d)
            yield from self.stand_up()

    def g_tag(self, game):
        self.can_interrupt = False
        self.game = game
        w = self.world
        try:
            yield from self.stand_up()
            while game.active and game.rounds > 0 and w.time < game.deadline:
                o = game.other(self)
                if w.time < game.freeze:
                    self.vx_target = 0.0
                    if abs(self.vx) < 15:
                        self.set_anim("idle")
                    yield
                    continue
                dx = o.x - self.x
                if game.runner is self:
                    away = -1 if dx > 0 else 1
                    left, right = w.bounds()
                    if (away < 0 and self.x < left + self.w0 * 1.6) or \
                            (away > 0 and self.x > right - self.w0 * 1.6):
                        away = -away
                    self.vx_target = away * self.run * 0.8
                    self.set_anim("run")
                    if not self.air and random.random() < 0.004:
                        yield from self.jump(self.h * 0.7, away * self.run * 0.5,
                                             windup=False, halt=False)
                else:
                    self.vx_target = (1 if dx > 0 else -1) * self.run
                    self.set_anim("run")
                    if abs(dx) < self.w0 * 0.6:
                        game.runner = self
                        game.rounds -= 1
                        game.freeze = w.time + 0.6
                        self.add_hearts(1)
                yield
        finally:
            game.active = False
            self.game = None
        yield from self.halt()
        yield from self.sit_down()
        yield from self.wait(random.uniform(2.5, 4.5))
        yield from self.stand_up()
