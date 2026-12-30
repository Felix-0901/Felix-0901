"""Weekly profile graphics. Read only public project metadata and the contribution calendar."""
import collections
import datetime
import html
import itertools
import json
import math
import os
import subprocess
from xml.etree import ElementTree


def api(endpoint, payload=None, method=None):
    cmd = ['gh', 'api', endpoint]
    if method:
        cmd += ['--method', method]
    if payload is not None:
        cmd += ['--input', '-']
    body = json.dumps(payload) if payload is not None else None
    return json.loads(subprocess.check_output(cmd, text=True, input=body))


def activity(login):
    query = '''query($login: String!) {
      user(login: $login) { contributionsCollection {
        totalCommitContributions
        totalPullRequestContributions
        contributionCalendar { weeks { contributionDays {
          date contributionCount contributionLevel weekday
        } } }
      } }
    }'''
    res = api('graphql', {'query': query, 'variables': {'login': login}})
    return res['data']['user']['contributionsCollection']


def languages(login):
    counts = collections.Counter()
    projects = 0
    for page in itertools.count(1):
        repos = api(f'users/{login}/repos?type=owner&per_page=100&page={page}')
        for repo in repos:
            if repo['private'] or repo['fork'] or repo['name'].casefold() == login.casefold():
                continue
            if repo['owner']['login'].casefold() != login.casefold():
                continue
            counts.update(api('repos/' + repo['full_name'] + '/languages'))
            projects += 1
        if len(repos) < 100:
            break
    if not counts.total():
        raise ValueError('No language data')
    return counts, projects


def card(title, subtitle, fill):
    return [f'''<svg xmlns="http://www.w3.org/2000/svg" width="480" height="250" viewBox="0 0 480 250" role="img">
<title>{title} · {subtitle}</title>
<style>
text{{font-family:system-ui,sans-serif;fill:#393640;font-size:18px}}
.label{{font-family:monospace;font-size:15px;fill:#536760}}
.heading{{font-family:Georgia,serif;font-size:30px;font-weight:600}}
.value{{font-size:19px;font-weight:650;text-anchor:end;font-variant-numeric:tabular-nums}}
</style>
<rect width="480" height="250" rx="19" fill="{fill}"/>
<text x="25" y="44" class="heading">{title}</text>
<text x="26" y="71" class="label">{subtitle}</text>''']


def stats_card(data):
    days = [d for w in data['contributionCalendar']['weeks'] for d in w['contributionDays']]
    longest = max((len(list(group)) for flag, group in itertools.groupby(days, key=lambda d: d['contributionCount'] > 0) if flag), default=0)
    busiest = max(d['contributionCount'] for d in days)
    svg = card('GitHub stats', 'Rolling year · ' + days[-1]['date'], '#e3eee6')
    svg.append('<path stroke="#c4d7ca" d="M26 88H454"/>')
    metrics = [
        ('Commit contributions', f'{data["totalCommitContributions"]:,}', 'M-10 0H-5M5 0H10M5 0a5 5 0 1 0-10 0 5 5 0 1 0 10 0'),
        ('Pull requests opened', f'{data["totalPullRequestContributions"]:,}', 'M-6-4v12M-6-4a2.5 2.5 0 1 1 .1 0M1-5H4Q7-5 7-2V4M4-8L1-5 4-2M7 4a2.5 2.5 0 1 0 .1 0'),
        ('Longest streak', f'{longest} day' + ('s' if longest != 1 else ''), 'M-8-6H8V8H-8ZM-8-1H8M-4-9V-4M4-9V-4M-3 3L-1 5 3 1'),
        ('Most contributions in a day', f'{busiest:,}', 'M-9 7v-6M-3 7V-4M3 7V-8M9 7V-2'),
    ]
    for i, (label, value, icon) in enumerate(metrics):
        y = 119 + 35*i
        svg.append(f'<path transform="translate(36 {y-6})" stroke="#417262" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" fill="none" d="{icon}"/><text x="60" y="{y}">{label}</text><text x="454" y="{y}" class="value">{value}</text>')
    return '\n'.join(svg + ['</svg>'])


def language_card(counts, projects):
    items = counts.most_common()
    if len(items) > 6:
        items = items[:5] + [('Other', sum(n for _, n in items[5:]))]
    svg = card('Code by language', f'{projects} public projects · by bytes', '#f7eee1')
    svg.append('<clipPath id="bar"><rect x="26" y="91" width="428" height="16" rx="8"/></clipPath>')
    colors = ['#41776b', '#cf8660', '#7973a0', '#c9a043', '#6598b2', '#9b918a']
    x = 26
    for i, (name, size) in enumerate(items):
        color = colors[i]
        frac = size / counts.total()
        pct = f'{100*frac:.1f}%' if frac >= 0.0005 else '&lt;0.1%'
        a, b = 27 + (i % 2)*225, 146 + i//2*37
        label = html.escape(name)
        font = ' style="font-size:14px"' if len(name) > 11 else ''
        svg.append(f'<rect x="{x:.2f}" y="91" width="{428*frac:.2f}" height="16" fill="{color}" clip-path="url(#bar)"/><circle cx="{a+6}" cy="{b-6}" r="6" fill="{color}"/><text x="{a+20}" y="{b}"{font}>{label}</text><text class="value" x="{a+201}" y="{b}">{pct}</text>')
        x += 428*frac
    return '\n'.join(svg + ['</svg>'])


def snake(weeks, offset):
    # Enter each busy week at one edge, exit at the opposite edge.
    # Empty stretches undulate instead of covering every empty cell.
    pos = [(-1, 3)]
    busy = [any(d['contributionCount'] for d in w['contributionDays']) for w in weeks]
    for col, has_food in enumerate(busy):
        y = pos[-1][1]
        pos.append((col, y))
        if has_food or (col + 1 < len(busy) and busy[col+1]):
            goal = 6 if y < 3 else 0
        else:
            goal = round(3 + 2*math.sin(col*.77))
        while y != goal:
            y += 1 if goal > y else -1
            pos.append((col, y))
    # Start on the edge in week zero if it has contributions.
    if busy[0]:
        pos = [(-1, 6), (0, 6), (0, 5), (0, 4)] + pos[1:]
    pos.append((len(weeks), pos[-1][1]))
    times = {p: i for i, p in enumerate(pos)}
    tick = 105
    steps = len(pos)+22
    duration = steps*tick
    def pct(i):
        return f'{100*i/steps:.4f}%'
    keyframes = []
    for i, (x, y) in enumerate(pos):
        keyframes.append(f'{pct(i)}{{transform:translate({offset+7+17*x:g}px,{117+y*17}px)}}')
    style = (f'<style>@keyframes crawl{{{"".join(keyframes)}100%{{transform:translate({offset+7+17*len(weeks):g}px,{117+pos[-1][1]*17}px)}}}}'
             f'@keyframes show{{0%,{pct(len(pos))},100%{{opacity:0}}{pct(1)},{pct(len(pos)-2)}{{opacity:1}}}}'
             '@keyframes nibble{0%,10%{fill:#dce6de}14%,100%{fill:var(--level)}}'
             '.segment{opacity:0}@media(prefers-reduced-motion:no-preference){'
             f'.segment{{animation:crawl {duration}ms linear infinite, show {duration}ms linear infinite}}'
             f'.food{{animation:nibble {duration}ms linear infinite}}' + '}</style>')
    body = []
    for i, color in reversed(list(enumerate(['#372e42','#58465d','#805973','#a96a75','#c57c6d','#d8916e','#e7a979','#edbd86']))):
        size = 19 if i == 0 else 16 - .67*i
        body.append(f'<g class="segment" style="animation-delay:{i*tick}ms"><rect x="{-size/2:g}" y="{-size/2:g}" width="{size:g}" height="{size:g}" rx="{size*.36:g}" fill="{color}" stroke="#fff6df" stroke-width="1"/>')
        if i == 0:
            body.append('<g fill="#fff9df"><circle cx="-4" cy="-1" r="2"/><circle cx="4" cy="-1" r="2"/></g><path d="M-2.5 4Q0 6 2.5 4" stroke="#fff9df" fill="none" stroke-width="1.5" stroke-linecap="round"/>')
        body.append('</g>')
    return style, ''.join(body), {p: tick*i for p, i in times.items()}


def render(weeks):
    palette = dict(zip(['NONE', 'FIRST_QUARTILE', 'SECOND_QUARTILE', 'THIRD_QUARTILE', 'FOURTH_QUARTILE'],
                       ['#dce6de', '#b7d6c4', '#89b59f', '#548a7a', '#335e58']))
    days = [d for w in weeks for d in w['contributionDays']]
    if not days or len(weeks) > 54:
        raise ValueError(f'Unexpected calendar: {len(days)} days, {len(weeks)} weeks')
    total = sum(int(d['contributionCount']) for d in days)
    active = sum(d['contributionCount'] > 0 for d in days)
    first, last = [datetime.date.fromisoformat(d['date']) for d in (days[0], days[-1])]
    period = f'{first:%d %b %Y} – {last:%d %b %Y}'
    svg = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 271" width="960" height="271" role="img">
<title>{total:,} contributions across {active} days, {period}</title>
<style>
text {{font-family:system-ui,sans-serif;fill:#37353f}}
.note {{font:16px monospace;fill:#48685e}}
@keyframes blink {{0%,44%,50%,100% {{transform:scaleY(1)}} 47% {{transform:scaleY(.09)}}}}
@keyframes wave {{0%,100% {{transform:rotate(0)}} 50% {{transform:rotate(-16deg)}}}}
@keyframes drift {{0%,100% {{transform:translateY(0)}} 50% {{transform:translateY(6px)}}}}
@media(prefers-reduced-motion:no-preference){{
.eyes {{animation:blink 5s infinite;transform-origin:0px 40px}}
.tail {{animation:wave 2.8s ease-in-out infinite;transform-origin:69px 66px}}
.bloom {{animation:drift 3.5s ease-in-out infinite}}
}}
</style>
<rect width="960" height="271" fill="#f6f4ec" rx="19"/>
<text x="32" y="57" font-size="33" font-weight="650">{total:,}<tspan dx="10" font-size="19" font-weight="400">contributions</tspan></text>
<text x="330" y="57" font-size="33" font-weight="650">{active}<tspan dx="10" font-size="19" font-weight="400">active days</tspan></text>
<text x="32" y="88" class="note">{period}</text>
<g transform="translate(813 13)" stroke="#4b444c" stroke-width="2.8" stroke-linejoin="round" stroke-linecap="round">
<path class="tail" d="M68 66 Q110 80 104 41 Q102 36 97 40 Q95 65 70 55" fill="#a8c4ba"/>
<path d="M14 54 Q5 43 16 29 L17 9 34 20 Q43 17 52 21 L68 10 70 30 Q80 51 65 56" fill="#fffbf4"/>
<path d="M19 16l1 11 8-5M64 17l-8 6 10 3" fill="#e8b8a2" stroke="none"/>
<g class="eyes" fill="#423d45"><ellipse cx="29" cy="40" rx="1.5" ry="2.6"/><ellipse cx="55" cy="40" rx="1.5" ry="2.6"/></g>
<path d="M36 44 q3 5 6 0 q3 5 6 0" fill="none" stroke-width="2"/>
<path d="M8 54h69l-5 28H13Z" fill="#d9b68b"/><path d="M39 54h9v13h-9" fill="#fae6c8" stroke="none"/>
<path d="M18 55q5-11 12 0v5q-6 7-12 0ZM55 55q5-11 12 0v5q-6 7-12 0Z" fill="#fffaf4"/>
</g>
<g transform="translate(781 51)"><g class="bloom" fill="#85ae9b">''' ]
    svg += [f'<ellipse cy="-8" rx="5" ry="8" transform="rotate({a})"/>' for a in range(0, 360, 60)]
    svg.append('<circle r="4" fill="#f0cb87"/></g></g>')
    offset = (960 - len(weeks) * 17 + 3) / 2
    style, body, elapsed = snake(weeks, offset)
    svg.append(style)
    for i, week in enumerate(weeks):
        for d in week['contributionDays']:
            x, y = offset + i * 17, 110 + int(d['weekday']) * 17
            color = palette[d["contributionLevel"]]
            attr = ""
            if d["contributionCount"]:
                when = elapsed[i, d["weekday"]]
                attr = f'class="food" style="--level:{color};animation-delay:{when}ms"'
            svg.append(f'<rect x="{x}" y="{y}" width="14" height="14" rx="4" fill="{color}" {attr}/>')
    svg.append(body)
    svg.append('<text x="31" y="253" class="note">GitHub activity</text><text x="730" y="253" class="note">Less</text>')
    for i, color in enumerate(palette.values()):
        svg.append(f'<rect x="{786+17*i}" y="241" width="14" height="14" rx="4" fill="{color}"/>')
    svg.append('<text x="883" y="253" class="note">More</text></svg>')
    return '\n'.join(svg)


def publish(files):
    # Keep the three cards on one consistent revision of the activity branch.
    base = 'repos/' + os.environ['GITHUB_REPOSITORY'] + '/git/'
    head = api(base + 'ref/heads/activity')['object']['sha']
    previous = api(base + 'commits/' + head)['tree']['sha']
    entries = []
    for name, content in files.items():
        ElementTree.fromstring(content)
        entries.append({'path': name, 'type': 'blob', 'mode': '100644', 'content': content})
    tree = api(base + 'trees', {'base_tree': previous, 'tree': entries})['sha']
    if tree == previous:
        return
    commit = api(base + 'commits', {'message': 'Refresh stats, language mix and contribution snake',
                                    'parents': [head], 'tree': tree})
    api(base + 'refs/heads/activity', {'sha': commit['sha'], 'force': False}, method='PATCH')


def dashboard(stats, langs, mobile=False):
    # Match the full width of the calendar, even in wide README views.
    w, h, x, y = (480, 516, 0, 266) if mobile else (976, 250, 496, 0)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<title>GitHub activity and language share</title>{stats}'
            f'<g transform="translate({x} {y})">{langs}</g></svg>')


if __name__ == '__main__':
    owner = os.environ['GITHUB_REPOSITORY_OWNER']
    data = activity(owner)
    today = datetime.datetime.now(datetime.timezone.utc).date()
    start = today - datetime.timedelta(days=364)
    weeks = data['contributionCalendar']['weeks']
    for week in weeks:
        week['contributionDays'] = [d for d in week['contributionDays']
            if start <= datetime.date.fromisoformat(d['date']) <= today]
    weeks[:] = [w for w in weeks if w['contributionDays']]
    print('Calendar:', len(weeks), 'weeks,', sum(len(w['contributionDays']) for w in weeks), 'days')
    stats = stats_card(data)
    langs = language_card(*languages(owner))
    publish({'stats.svg': stats, 'languages.svg': langs,
             'overview.svg': dashboard(stats, langs),
             'overview-mobile.svg': dashboard(stats, langs, True),
             'garden.svg': render(data['contributionCalendar']['weeks'])})
