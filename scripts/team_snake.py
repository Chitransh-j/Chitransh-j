#!/usr/bin/env python3
"""Draw a year of contributions as a game of snake, played by a football team.

Usage: team_snake.py OUTPUT.svg [YEAR]

The ball is the snake's head. Dijkstra's algorithm finds its cheapest way to the
next square, without ever running into its own team. A new player joins as more
squares are eaten, until all eleven are on.

Without a YEAR, the date picks one, so each day replays a different season.
Contributions come from GitHub through its CLI, so `gh` has to be logged in.
"""
import heapq
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ACCOUNT = "Chitransh-j"
MIN_DAYS = 30  # years with fewer active days than this are left out of the rotation

W, H = 846, 244
LEFT, TOP, CELL, PITCH = 24, 85, 12, 15
TEAM = 11
TICK, HOLD = 0.11, 2.8  # seconds per square, and the pause at full time

NAVY, SKY, GOLD, PALE = "#0a2536", "#7cc0ee", "#ffd23f", "#d5e8f5"
SHADES = {1: "#1f5a80", 2: "#3686b5", 3: "#62b0e2", 4: "#b4e0fb"}
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def players_on(eaten, total):
    """Player 1 starts; the rest join at even intervals."""
    return sum(eaten >= math.ceil(total * n / TEAM) for n in range(TEAM))


def cheapest_routes(start, body, left, weeks):
    """Dijkstra: a square to eat costs 1, an empty one 2, the touchline 3.

    A square held by the team opens up once the last player has left it.
    """
    opens = {}
    for behind, cell in enumerate(body, 1):
        opens[cell] = max(opens.get(cell, 0), len(body) + 1 - behind)
    cost, came, done = {start: 0}, {}, set()
    queue = [(0, 0, start)]
    while queue:
        so_far, steps, cell = heapq.heappop(queue)
        if cell in done:
            continue
        done.add(cell)
        for dx, dy in ((1, 0), (0, 1), (0, -1), (-1, 0)):
            ahead = (cell[0] + dx, cell[1] + dy)
            if not (-1 <= ahead[0] <= weeks and -1 <= ahead[1] <= 7):
                continue
            if steps + 1 <= opens.get(ahead, 0):
                continue
            inside = 0 <= ahead[0] < weeks and 0 <= ahead[1] < 7
            price = so_far + (1 if ahead in left else 2 if inside else 3)
            if price < cost.get(ahead, math.inf):
                cost[ahead], came[ahead] = price, cell
                heapq.heappush(queue, (price, steps + 1, ahead))
    return cost, came


def unwind(came, cell):
    route = []
    while cell in came:
        route.append(cell)
        cell = came[cell]
    return route[::-1]


def advance(path, left, total, route):
    """Play a route. Returns the new state, or None if the ball hits the team."""
    path, left = path[:], set(left)
    for cell in route:
        team = players_on(total - len(left), total)
        if cell in path[-team:]:
            return None
        path.append(cell)
        left.discard(cell)
    return path, left


def last_player(path, team):
    """Where the last player is, or None while the team is still coming on."""
    if team < len(path) and path[-1 - team][0] >= -1:
        return path[-1 - team]
    return None


def play(squares, weeks, patience):
    total, left = len(squares), set(squares)
    path = [(-3, 3), (-2, 3), (-1, 3)]
    while left:
        team = players_on(total - len(left), total)
        cost, came = cheapest_routes(path[-1], path[-2:-2 - team:-1], left, weeks)
        oldest = min(week for week, _ in left)
        targets = sorted((c for c in left if c in cost), key=lambda c: (cost[c] + patience * (c[0] - oldest), c))
        for target in targets:
            state = advance(path, left, total, unwind(came, target))
            if not state:
                continue
            # Only go if the ball could still follow its own tail out afterwards
            after, rest = state
            team = players_on(total - len(rest), total)
            way_out, _ = cheapest_routes(after[-1], after[-2:-2 - team:-1], rest, weeks)
            tail = last_player(after, team)
            if tail is None or tail in way_out:
                path, left = state
                break
        else:
            tail = last_player(path, players_on(total - len(left), total))
            step = unwind(came, tail if tail in came else max(came, key=cost.get))[:1]
            state = advance(path, left, total, step)
            if not state or len(path) > 5000:
                raise RuntimeError("the ball is trapped")
            path, left = state
    # Full time: leave on the right, far enough for the whole team to follow
    cost, came = cheapest_routes(path[-1], path[-2:-2 - TEAM:-1], left, weeks)
    side = min(((weeks, row) for row in range(7) if (weeks, row) in cost), key=cost.get)
    path += unwind(came, side)
    return path + [(weeks + n, side[1]) for n in range(1, TEAM + 4)]


def best_game(squares, weeks):
    return min((play(squares, weeks, patience) for patience in (0.5, 1, 2)), key=len)


def draw(calendar, title):
    weeks = calendar["weeks"]
    days = {(w, d["weekday"]): d for w, week in enumerate(weeks) for d in week["contributionDays"]}
    squares = {cell: d for cell, d in days.items() if d["contributionCount"]}
    total, contributions = len(squares), sum(d["contributionCount"] for d in squares.values())
    path = best_game(set(squares), len(weeks))
    loop = (len(path) - 1) * TICK + HOLD
    pct = lambda seconds: f"{100 * seconds / loop:.2f}%"
    centre = lambda cell: (LEFT + cell[0] * PITCH + CELL // 2, TOP + cell[1] * PITCH + CELL // 2)
    css, body = [], []

    # The pitch, then a square for every day with contributions
    body.append(f'<pattern id="day" x="{LEFT}" y="{TOP}" width="{PITCH}" height="{PITCH}" patternUnits="userSpaceOnUse"><rect width="{CELL}" height="{CELL}" rx="3" fill="#fff" fill-opacity=".07"/></pattern>')
    columns = []
    for w in range(len(weeks)):
        rows = [row for week, row in days if week == w]
        columns.append(f"M{LEFT + w * PITCH} {TOP + min(rows) * PITCH}h{PITCH}v{len(rows) * PITCH}h-{PITCH}z")
    body.append(f'<path d="{"".join(columns)}" fill="url(#day)"/>')
    month = None
    for w, week in enumerate(weeks):
        first = week["contributionDays"][0]["date"]
        if first[5:7] != month and (int(first[8:]) <= 7 or w == 0) and w < len(weeks) - 2:
            name = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[int(first[5:7]) - 1]
            body.append(f'<text x="{LEFT + w * PITCH}" y="66" font-size="12" fill="#9dbdd0">{name}</text>')
            month = first[5:7]

    eaten, crowd, joins = {}, 0, {1: (0, 0)}
    for tick, cell in enumerate(path):
        if cell in squares and cell not in eaten:
            eaten[cell] = tick
            crowd += squares[cell]["contributionCount"]
            for number in range(max(joins) + 1, players_on(len(eaten), total) + 1):
                joins[number] = (tick, crowd)
    for i, (cell, tick) in enumerate(eaten.items()):
        x, y = LEFT + cell[0] * PITCH, TOP + cell[1] * PITCH
        shade = SHADES[LEVELS[squares[cell]["contributionLevel"]]]
        css.append(f"@keyframes e{i}{{{pct(tick * TICK - 0.05)}{{opacity:1}}{pct(tick * TICK)},{pct(loop - 0.7)}{{opacity:0}}}}")
        body.append(f'<rect class="e" style="animation-name:e{i}" x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{shade}"/>')

    # One run, shared by everyone: each player is one square later than the last
    corners = [i for i in range(len(path)) if i in (0, len(path) - 1)
               or (path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]) != (path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1])]
    at = lambda i: "transform:translate({}px,{}px)".format(*centre(path[i]))
    css.append("@keyframes run{" + "".join(f"{pct(i * TICK)}{{{at(i)}}}" for i in corners) + f"100%{{{at(-1)}}}}}")
    for number in sorted(joins, reverse=True):
        start = joins[number][0] * TICK
        if number > 1:
            css.append(f"@keyframes j{number}{{0%,{pct(start)}{{opacity:0}}{pct(start + 0.25)},100%{{opacity:1}}}}")
        body.append(
            f'<g class="j" style="animation-name:j{number}"><g class="run" style="animation-delay:{number * TICK:.2f}s">'
            f'<circle r="8" fill="{GOLD}" stroke="{NAVY}"/><text y="3.4" font-size="9.5" font-weight="800" text-anchor="middle" fill="{NAVY}">{number}</text></g></g>')
    body.append(f'<g class="run"><circle r="6.5" fill="#fff" stroke="{NAVY}"/><path d="M0-2.6 2.5-.8 1.5 2.1h-3L-2.5-.8z" fill="{NAVY}"/></g>')

    # Commentary
    lines = [(0, f"Kick-off: {contributions:,} contributions on the pitch", PALE)]
    lines += [(tick, f"Number {n} joins, {so_far:,} contributions eaten", PALE) for n, (tick, so_far) in sorted(joins.items()) if n > 1]
    lines.append((max(eaten.values()) + 1, f"Full time: all {contributions:,} eaten by the full {'eleven' if len(joins) == TEAM else 'team'}", GOLD))
    for i, (tick, text, colour) in enumerate(lines):
        start = tick * TICK
        end = lines[i + 1][0] * TICK if i + 1 < len(lines) else loop - 0.3
        before = f"0%,{pct(start)}{{opacity:0}}" if i else "0%{opacity:0}"
        css.append(f"@keyframes s{i}{{{before}{pct(start + 0.15)},{pct(end - 0.15)}{{opacity:1}}{pct(end)},100%{{opacity:0}}}}")
        body.append(f'<text class="s" style="animation-name:s{i}" x="{LEFT}" y="228" font-size="17" font-weight="600" fill="{colour}"{"" if i == 0 else " opacity=" + chr(34) + "0" + chr(34)}>{text}</text>')

    font = "system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" font-family="{font}">
<title>{title}: {contributions:,} GitHub contributions on {total} days, eaten by a football team playing snake.</title>
<style>.e,.j,.s{{animation:{loop:.2f}s linear infinite}}.run{{animation:run {loop:.2f}s linear infinite backwards}}{"".join(css)}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.run{{display:none}}}}</style>
<rect width="{W}" height="{H}" rx="14" fill="{NAVY}"/>
<text x="{LEFT}" y="40" font-size="24" font-weight="800" letter-spacing="-.4" fill="#fff">{title}</text>
<text x="{W - LEFT}" y="39" font-size="15" text-anchor="end" fill="{SKY}">{contributions:,} contributions on {total} days</text>
{chr(10).join(body)}
</svg>
"""


def ask_github(query, **variables):
    fields = {"query": query, "login": ACCOUNT, **variables}
    command = ["gh", "api", "graphql"]
    for name, value in fields.items():
        command += ["-f", f"{name}={value}"]
    try:
        answer = subprocess.run(command, check=True, capture_output=True, text=True).stdout
    except FileNotFoundError:
        sys.exit("This needs the GitHub CLI: https://cli.github.com")
    except subprocess.CalledProcessError as error:
        sys.exit(f"GitHub CLI: {error.stderr.strip()}")
    return json.loads(answer)["data"]["user"]["contributionsCollection"]


def season(year):
    """Return a year's calendar and how many days in it have contributions."""
    calendar = ask_github(
        """query($login: String!, $start: DateTime!, $end: DateTime!) {
          user(login: $login) { contributionsCollection(from: $start, to: $end) { contributionCalendar {
            weeks { contributionDays { date weekday contributionCount contributionLevel } }
          } } }
        }""",
        start=f"{year}-01-01T00:00:00Z", end=f"{year}-12-31T23:59:59Z",
    )["contributionCalendar"]
    return calendar, sum(d["contributionCount"] > 0 for week in calendar["weeks"] for d in week["contributionDays"])


def todays_season(day):
    years = sorted(ask_github("query($login: String!) { user(login: $login) { contributionsCollection { contributionYears } } }")["contributionYears"])
    turn = day.toordinal() % len(years) if years else 0
    for year in years[turn:] + years[:turn]:
        calendar, active = season(year)
        if active >= MIN_DAYS:
            return year, calendar
    sys.exit(f"No year has {MIN_DAYS} days of contributions yet")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or not all(year.isdecimal() for year in sys.argv[2:]):
        sys.exit(__doc__)
    if len(sys.argv) == 3:
        chosen = int(sys.argv[2])
        data, active_days = season(chosen)
        if not active_days:
            sys.exit(f"No contributions in {chosen}")
    else:
        chosen, data = todays_season(datetime.now(timezone.utc).date())
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(draw(data, f"The {chosen} season"), encoding="utf-8")
    print(f"Drew the {chosen} season in {output}")
