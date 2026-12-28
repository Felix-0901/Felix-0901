"""Draw the profile owner's GitHub contribution calendar. No third-party services."""
import base64, datetime, json, os, subprocess


def api(*args, payload=None):
    cmd = ['gh', 'api', *args]
    if payload is not None:
        cmd += ['--input', '-']
    body = json.dumps(payload) if payload is not None else None
    return json.loads(subprocess.check_output(cmd, text=True, input=body))


def calendar():
    query = '''query($login: String!) {
      user(login: $login) { contributionsCollection {
        contributionCalendar { weeks { contributionDays {
          date contributionCount contributionLevel weekday
        } } }
      } }
    }'''
    res = api('graphql', payload={'query': query, 'variables': {'login': os.environ['GITHUB_REPOSITORY_OWNER']}})
    return res['data']['user']['contributionsCollection']['contributionCalendar']['weeks']


def render(weeks):
    palette = dict(zip(['NONE', 'FIRST_QUARTILE', 'SECOND_QUARTILE', 'THIRD_QUARTILE', 'FOURTH_QUARTILE'],
                       ['#dce6de', '#b7d6c4', '#89b59f', '#548a7a', '#335e58']))
    days = [d for w in weeks for d in w['contributionDays']]
    assert 350 <= len(days) <= 367 and 51 <= len(weeks) <= 54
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
    for i, week in enumerate(weeks):
        for d in week['contributionDays']:
            x, y = offset + i * 17, 110 + int(d['weekday']) * 17
            svg.append(f'<rect x="{x}" y="{y}" width="14" height="14" rx="4" fill="{palette[d["contributionLevel"]]}"/>')
    svg.append('<text x="31" y="253" class="note">GitHub activity</text><text x="730" y="253" class="note">Less</text>')
    for i, color in enumerate(palette.values()):
        svg.append(f'<rect x="{786+17*i}" y="241" width="14" height="14" rx="4" fill="{color}"/>')
    svg.append('<text x="883" y="253" class="note">More</text></svg>')
    return '\n'.join(svg).encode()


if __name__ == '__main__':
    out = render(calendar())
    base = 'repos/' + os.environ['GITHUB_REPOSITORY'] + '/contents'
    files = api(base + '?ref=activity')
    data = {'message': 'Refresh the public activity calendar', 'branch': 'activity',
            'content': base64.b64encode(out).decode()}
    for item in files:
        if item['name'] == 'garden.svg':
            data['sha'] = item['sha']
            if base64.b64decode(api(base+'/garden.svg?ref=activity')['content']) == out:
                raise SystemExit(0)
    api(base + '/garden.svg', '-X', 'PUT', payload=data)
