import heapq
import math
import random
import sys
from datetime import date, datetime, timezone
from pathlib import Path

W, H = 846, 500
LEFT, RIGHT, TOP, BOTTOM = 24, 800, 88, 424
MID = (TOP + BOTTOM) / 2
GOAL = 0  
FORMATIONS = ["433", "442", "352", "343"]
STEP, LOOP = 0.6, 17.0  

SKY, NAVY, GOLD, WHITE = "#7cc0ee", "#0a2536", "#ffd23f", "#ffffff"


def line_up(rng):
    formation = rng.choice(FORMATIONS)
    nodes = {1: (62, MID)}
    shirt = 2
    for x, count in zip((215, 415, 610), map(int, formation)):
        gap = (BOTTOM - TOP) / count
        for i in range(count):
            nodes[shirt] = (
                x + rng.uniform(-32, 32),
                TOP + gap * (i + 0.5) + rng.uniform(-10, 10),
            )
            shirt += 1
    nodes[GOAL] = (RIGHT - 2, MID)
    return formation, nodes


def side(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def crosses(a, b, c, d):
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def gap_to_line(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)
    t = max(0, min(1, t))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def passes(rng, nodes):
    """Shortest passes first, skipping any that cross another or hit a player."""
    ids = list(nodes)
    pairs = sorted(
        (math.dist(nodes[a], nodes[b]), a, b)
        for i, a in enumerate(ids) for b in ids[i + 1:]
    )
    edges = {}
    for length, a, b in pairs:
        pa, pb = nodes[a], nodes[b]
        if length > 265:
            continue
        if any(gap_to_line(nodes[n], pa, pb) < 24 for n in ids if n not in (a, b)):
            continue
        if any(crosses(pa, pb, nodes[c], nodes[d]) for c, d in edges):
            continue
        edges[a, b] = max(1, min(9, round(length / 50 + rng.uniform(-2, 4))))
    return edges


def dijkstra(edges, start, goal):
    """Return (order settled as [(node, cost)], predecessor of each node)."""
    graph = {}
    for (a, b), risk in edges.items():
        graph.setdefault(a, []).append((b, risk))
        graph.setdefault(b, []).append((a, risk))
    best, previous, settled = {start: 0}, {}, []
    done, queue = set(), [(0, start)]
    while queue:
        cost, node = heapq.heappop(queue)
        if node in done:
            continue
        done.add(node)
        settled.append((node, cost))
        if node == goal:
            break
        for neighbour, risk in graph.get(node, []):
            if cost + risk < best.get(neighbour, math.inf):
                best[neighbour] = cost + risk
                previous[neighbour] = node
                heapq.heappush(queue, (cost + risk, neighbour))
    return settled, previous


def kick_off(day):
    """Redraw until the winning move has at least four passes."""
    rng = random.Random(day.isoformat())
    while True:
        formation, nodes = line_up(rng)
        edges = passes(rng, nodes)
        settled, previous = dijkstra(edges, 1, GOAL)
        if settled[-1][0] != GOAL:
            continue
        route = [GOAL]
        while route[-1] != 1:
            route.append(previous[route[-1]])
        if len(route) >= 5:
            return formation, nodes, edges, settled, previous, route[::-1]


def draw(day):
    formation, nodes, edges, settled, previous, route = kick_off(day)
    css, body = [], []

    def animate(name, frames):
        stops = "".join(f"{100 * t / LOOP:.2f}%{{{rule}}}" for t, rule in frames)
        css.append(f"@keyframes {name}{{{stops}}}.{name}{{animation:{name} {LOOP}s linear infinite}}")

    def appear(name, start, end=LOOP - 0.6):
        frames = [(0, "opacity:0"), (start, "opacity:0"), (start + 0.2, "opacity:1"),
                  (end, "opacity:1"), (min(end + 0.2, LOOP), "opacity:0")]
        if end + 0.2 < LOOP:
            frames.append((LOOP, "opacity:0"))
        animate(name, frames)

    def segment(a, b, extra):
        (x1, y1), (x2, y2) = nodes[a], nodes[b]
        return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" {extra}/>'

    # Pitch
    stripe = (RIGHT - LEFT) / 10
    for i in range(0, 10, 2):
        body.append(f'<rect x="{LEFT + i * stripe:.1f}" y="{TOP}" width="{stripe:.1f}" height="{BOTTOM - TOP}" fill="#fff" opacity=".035"/>')
    centre = (LEFT + RIGHT) / 2
    body.append(
        '<g fill="none" stroke="#fff" stroke-opacity=".22" stroke-width="1.5">'
        f'<rect x="{LEFT}" y="{TOP}" width="{RIGHT - LEFT}" height="{BOTTOM - TOP}"/>'
        f'<path d="M{centre} {TOP}V{BOTTOM}M{LEFT} {MID - 88}h104v176h-104M{RIGHT} {MID - 88}h-104v176h104"/>'
        f'<circle cx="{centre}" cy="{MID}" r="52"/></g>'
    )
    net = "".join(f"M{RIGHT + 6 * i} {MID - 36}v72" for i in range(1, 5))
    net += "".join(f"M{RIGHT} {MID - 36 + 12 * i}h24" for i in range(7))
    body.append(f'<path d="{net}" stroke="#fff" stroke-opacity=".5" fill="none"/>')

    # Every pass, then the passes the algorithm keeps
    for a, b in edges:
        body.append(segment(a, b, 'stroke="#fff" stroke-opacity=".2" stroke-width="1.5"'))
    for i, (node, _) in enumerate(settled[1:], 1):
        appear(f"t{i}", 0.6 + i * STEP)
        body.append(segment(previous[node], node, f'class="t{i}" stroke="{SKY}" stroke-width="2.5"'))

    # The winning route
    found = 0.6 + len(settled) * STEP + 0.3
    for i, (a, b) in enumerate(zip(route, route[1:])):
        appear(f"r{i}", found + i * 0.2)
        body.append(segment(a, b, f'class="r{i}" stroke="{GOLD}" stroke-width="5" stroke-linecap="round"'))

    for (a, b), risk in edges.items():
        x, y = (nodes[a][0] + nodes[b][0]) / 2, (nodes[a][1] + nodes[b][1]) / 2
        body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="{NAVY}"/><text x="{x:.1f}" y="{y + 4.5:.1f}" class="m" font-size="13" fill="#d5e8f5">{risk}</text>')

    # Players: hollow until settled
    for i, (node, _) in enumerate(settled):
        if node != GOAL:
            appear(f"p{i}", 0.6 + i * STEP)
    order = {node: i for i, (node, _) in enumerate(settled)}
    for node, (x, y) in nodes.items():
        if node == GOAL:
            continue
        at = f'x="{x:.1f}" y="{y + 5:.1f}" class="m b" font-size="15"'
        body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="15" fill="{NAVY}" stroke="{SKY}" stroke-width="2"/><text {at} fill="{SKY}">{node}</text>')
        if node in order:
            colour = GOLD if node in route else SKY
            body.append(f'<g class="p{order[node]}"><circle cx="{x:.1f}" cy="{y:.1f}" r="16" fill="{SKY}"/><text {at} fill="{NAVY}">{node}</text></g>')
            if colour == GOLD:
                hop = route.index(node)
                body.append(f'<circle class="r{min(hop, len(route) - 2)}" cx="{x:.1f}" cy="{y:.1f}" r="19" fill="none" stroke="{GOLD}" stroke-width="3"/>')

    # Ball: waits with the keeper, then follows the route
    run = found + len(route) * 0.2 + 0.4
    offset = lambda n: f"transform:translate({nodes[n][0] + (12 if n == GOAL else 0):.1f}px,{nodes[n][1] - (0 if n == GOAL else 19):.1f}px)"
    frames = [(0, offset(1)), (run, offset(1))]
    for hop, node in enumerate(route[1:], 1):
        arrive = run + hop * 0.6
        frames.append((arrive - 0.12, offset(node)))
        frames.append((arrive, offset(node)))
    scored = frames[-1][0]
    frames.append((LOOP, offset(GOAL)))
    animate("ball", frames)
    body.append(f'<g class="ball" style="{offset(GOAL)}"><circle r="7" fill="{WHITE}" stroke="{NAVY}" stroke-width="2"/><circle r="2.2" fill="{NAVY}"/></g>')

    # Commentary
    def say(name, start, end, text, colour="#d5e8f5", final=False):
        appear(name, start, end)
        hidden = "" if final else ' opacity="0"'
        body.append(f'<text class="{name}" x="{LEFT}" y="462" font-size="19" font-weight="600" fill="{colour}"{hidden}>{text}</text>')

    for i, (node, cost) in enumerate(settled):
        start = 0.6 + i * STEP
        end = start + STEP - 0.2 if i < len(settled) - 1 else run - 0.2
        if node == GOAL:
            text = f"Goal reached. Lowest total risk: {cost}"
        elif node == 1:
            text = "Kick-off. The keeper has the ball"
        else:
            text = f"Safest way to reach number {node}: risk {cost}"
        say(f"c{i}", start, end, text)
    say("play", run, scored - 0.2, "Playing the safest route…")
    moves = " → ".join(map(str, route[:-1]))
    say("goal", scored, LOOP - 0.6, f"GOAL! {moves} → net, total risk {settled[-1][1]}", GOLD, final=True)

    shape = "-".join(formation)
    font = "system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" font-family="{font}">
<title>Chitransh Jawere, software developer at SanDisk. Dijkstra's algorithm finds the safest passing route to goal.</title>
<style>.m{{text-anchor:middle}}.b{{font-weight:700}}{"".join(css)}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect width="{W}" height="{H}" rx="14" fill="{NAVY}"/>
<text x="{LEFT}" y="58" font-size="42" font-weight="800" letter-spacing="-1" fill="{WHITE}">Chitransh Jawere</text>
<text x="{W - LEFT}" y="38" font-size="17" text-anchor="end" fill="#d5e8f5">Software developer at SanDisk</text>
<text x="{W - LEFT}" y="62" font-size="15" text-anchor="end" fill="{SKY}">{day.day} {day:%b %Y}, playing {shape}</text>
{chr(10).join(body)}
<text x="{LEFT}" y="484" font-size="14" fill="#9dbdd0">Dijkstra's algorithm, live from the pitch. Each number is how risky that pass is.</text>
</svg>
"""


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    today = date.fromisoformat(sys.argv[2]) if len(sys.argv) == 3 else datetime.now(timezone.utc).date()
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(draw(today), encoding="utf-8")
