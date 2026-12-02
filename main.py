"""Assignment 1: Make a Car Drive Itself.
Run it with: python main.py
Keys: Left/Right = steer  Up/Down = speed  A = autopilot  C = curve speed  R = reset  Esc = quit
"""
import math
import pygame

# ---------------- Settings ----------------
WIDTH, HEIGHT = 900, 600
BG_COLOR = (235, 235, 225)             # light floor
LINE_COLOR = (40, 40, 40)              # dark line the car must follow
CAR_COLOR = (220, 60, 50)
SENSOR_COLOR = (0, 120, 255)
FINISH_COLOR = (0, 180, 0)
FPS = 60                               # loop runs 60 times per second
TURN_RATE = 4.0                        # degrees the car turns per frame at full steer
START = (450, 115, 0)                  # x, y, heading (degrees, 0 = pointing right)
SENSOR_DISTANCE = 25                   # pixels ahead of the car's centre
SENSOR_ANGLES = [-40, -20, 0, 20, 40]  # 5 sensors from far left (-40°) to far right (+40°)
KP = 0.04                              # proportional gain: how strongly steering reacts to error
MAX_SPEED = 9.0                        # Challenge C: speed when centred on a straight line
MIN_SPEED = 3.5                        # Challenge C: speed in sharp curves


class Car:
    def __init__(self, x, y, heading):
        self.x = x
        self.y = y
        self.heading = heading  # degrees: 0 = right, 90 = down (screen y grows downward)
        self.speed = 5.0        # default constant speed (pixels per frame)

    def move(self, steer):
        """steer: -1.0 = full left, 0.0 = straight, +1.0 = full right."""
        steer = max(-1.0, min(1.0, steer))    # keep steer between -1 and +1
        self.heading += steer * TURN_RATE     # 1. turn
        rad = math.radians(self.heading)      # 2. degrees to radians
        self.x += math.cos(rad) * self.speed  # 3. move forward in x
        self.y += math.sin(rad) * self.speed  #    and in y

    def draw(self, screen):
        rad = math.radians(self.heading)
        nose = (self.x + math.cos(rad) * 14, self.y + math.sin(rad) * 14)
        left = (self.x + math.cos(rad + 2.5) * 10, self.y + math.sin(rad + 2.5) * 10)
        right = (self.x + math.cos(rad - 2.5) * 10, self.y + math.sin(rad - 2.5) * 10)
        pygame.draw.polygon(screen, CAR_COLOR, [nose, left, right])


def make_track():
    """Draw the track once on its own surface, so sensors can read it."""
    track = pygame.Surface((WIDTH, HEIGHT))
    track.fill(BG_COLOR)
    pygame.draw.ellipse(track, LINE_COLOR, (100, 100, 700, 400), 30)
    return track


# ---------------- SENSE ----------------
def sensor_points(car):
    """Return a list of (x, y) points just ahead of the car."""
    points = []
    for angle in SENSOR_ANGLES:
        rad = math.radians(car.heading + angle)
        sx = car.x + math.cos(rad) * SENSOR_DISTANCE
        sy = car.y + math.sin(rad) * SENSOR_DISTANCE
        points.append((sx, sy))
    return points


def read_sensors(car, track):
    """Return one True/False per sensor point: is it on the dark line?"""
    return [on_line(track, sx, sy) for (sx, sy) in sensor_points(car)]


# ---------------- THINK ----------------
last_steer = 0.0  # stores the previous steering value in case the car loses the line
last_error = 0.0  # stores the latest line offset (in degrees) for Challenge C speed control


def brain(readings):
    """Proportional controller: steer in proportion to the line's offset."""
    global last_steer, last_error
    seen = [angle for angle, on in zip(SENSOR_ANGLES, readings) if on]  # angles of sensors on the line
    if not seen:                                                        # no sensor sees the line
        return last_steer                                               # repeat last turn to find it
    last_error = sum(seen) / len(seen)                                  # average offset (-left, +right)
    last_steer = KP * last_error                                        # smooth proportional steer
    return last_steer


# ---------------- Manual driving ----------------
def keyboard_steer():
    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT]:
        return -1.0
    if keys[pygame.K_RIGHT]:
        return 1.0
    return 0.0


def on_line(track, x, y):
    """True if the point (x, y) is inside the window and on the dark line."""
    if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
        return False
    r, g, b, _ = track.get_at((int(x), int(y)))
    return r + g + b < 300


def main():
    global last_steer, last_error

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Self-driving 2D car")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont(None, 24)

    track = make_track()
    car = Car(*START)
    autopilot = False
    adaptive_speed = True  # Challenge C toggle (press C to compare with constant speed)
    frames_off_line = 0
    steer = 0.0
    running = True

    # Wobble meter (Step 10)
    wobble = 0.0
    prev_steer = 0.0
    frames = 0

    # Fail-safe state (Challenge B)
    lost_frames = 0
    line_lost = False

    # Lap timer state (Challenge D)
    laps = 0
    lap_frames = 0
    last_lap_time = None

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_a:
                    autopilot = not autopilot
                elif event.key == pygame.K_c:
                    adaptive_speed = not adaptive_speed
                    if not adaptive_speed and not line_lost:
                        car.speed = 5.0
                elif event.key == pygame.K_r:
                    car = Car(*START)
                    last_steer = 0.0
                    last_error = 0.0
                    frames_off_line = 0
                    wobble = 0.0
                    prev_steer = 0.0
                    frames = 0
                    lost_frames = 0
                    line_lost = False
                    laps = 0
                    lap_frames = 0
                    last_lap_time = None
                elif event.key == pygame.K_UP:
                    car.speed += 0.5
                elif event.key == pygame.K_DOWN:
                    car.speed = max(0.0, car.speed - 0.5)

        readings = read_sensors(car, track)                         # SENSE

        # Challenge B: stop safely if no sensor sees the line for 30 frames (0.5 s)
        if autopilot and not any(readings):
            lost_frames += 1
            if lost_frames >= 30:
                car.speed = 0.0
                line_lost = True
        elif not line_lost:
            lost_frames = 0

        steer = brain(readings) if autopilot else keyboard_steer()  # THINK

        # Challenge C: slow down in curves based on how far off the line is
        if autopilot and adaptive_speed and not line_lost:
            factor = min(1.0, abs(last_error) / 40.0)
            car.speed = MAX_SPEED - factor * (MAX_SPEED - MIN_SPEED)

        prev_x = car.x
        car.move(steer)                                             # ACT

        wobble += abs(steer - prev_steer)
        prev_steer = steer
        frames += 1

        if not on_line(track, car.x, car.y):
            frames_off_line += 1

        # Challenge D: detect crossing the start line (left to right on the top straight)
        if not line_lost:
            lap_frames += 1
            if prev_x < START[0] <= car.x and abs(car.y - START[1]) < 45:
                laps += 1
                last_lap_time = lap_frames / FPS
                lap_frames = 0

        screen.blit(track, (0, 0))
        # Draw start/finish marker on screen (not on track, so sensors ignore it)
        pygame.draw.line(
            screen,
            FINISH_COLOR,
            (START[0], START[1] - 15),
            (START[0], START[1] + 15),
            3,
        )
        car.draw(screen)
        for (sx, sy) in sensor_points(car):
            pygame.draw.circle(screen, SENSOR_COLOR, (int(sx), int(sy)), 4)

        mode = "AUTOPILOT" if autopilot else "MANUAL"
        lap_str = f"{last_lap_time:.2f}s" if last_lap_time is not None else "--"
        curve_str = "ON" if adaptive_speed else "OFF"

        line1 = (
            f"{mode}   speed {car.speed:.1f}   steer {steer:+.2f}   "
            f"off line: {frames_off_line}   wobble: {wobble / frames:.3f}"
        )
        line2 = f"laps: {laps}   last lap: {lap_str}   curve slowdown [C]: {curve_str}"
        line3 = "[A] autopilot   [C] curve speed   [R] reset   [Up/Down] speed   [Esc] quit"

        screen.blit(font.render(line1, True, (20, 20, 20)), (12, 10))
        screen.blit(font.render(line2, True, (20, 20, 20)), (12, 34))
        screen.blit(font.render(line3, True, (90, 90, 90)), (12, 58))

        if line_lost:
            warn = font.render("LINE LOST: STOPPED", True, (200, 0, 0))
            screen.blit(warn, (WIDTH // 2 - warn.get_width() // 2, HEIGHT // 2))

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()