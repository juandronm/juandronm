"""Generate the "GitHub Stats" and "Top Languages" SVG cards for the profile README.

Usage: GITHUB_TOKEN=... python scripts/cards.py [username]
"""
import xml.etree.ElementTree as ET
from collections import Counter
from html import escape

from week_by_week import OUT, THEMES, USER, fetch

# shortcut: reads the first 100 repos and 20 languages per repo, paginate past 100 public repos
QUERY = """query($login:String!){user(login:$login){
pullRequests{totalCount} issues{totalCount}
repositoriesContributedTo(contributionTypes:[COMMIT,ISSUE,PULL_REQUEST,REPOSITORY]){totalCount}
contributionsCollection{totalCommitContributions}
repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){nodes{stargazerCount
languages(first:20,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""

HIDDEN = {"Jupyter Notebook"}  # notebooks store their outputs, so their size swamps real code
TOP = 6
T = THEMES["dark"]  # dark only, like the streak card beside them
W, PAD = 495, 25


def card(title, body, h):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" font-family="'Segoe UI',Ubuntu,sans-serif" font-size="14">
<rect width="{W}" height="{h}" rx="4.5" fill="#0D1117"/>
<text x="{PAD}" y="36" fill="{T['accent']}" font-size="18" font-weight="600">{title}</text>
{body}
</svg>
"""


def stats_card(user):
    rows = [
        ("Total stars", sum(r["stargazerCount"] for r in user["repositories"]["nodes"])),
        ("Commits (last year)", user["contributionsCollection"]["totalCommitContributions"]),
        ("Pull requests", user["pullRequests"]["totalCount"]),
        ("Issues", user["issues"]["totalCount"]),
        ("Contributed to (repos)", user["repositoriesContributedTo"]["totalCount"]),
    ]
    body = "\n".join(
        f'<text x="{PAD}" y="{68 + i * 26}" fill="{T["muted"]}">{label}</text>'
        f'<text x="{W - PAD}" y="{68 + i * 26}" text-anchor="end" font-weight="600" fill="{T["text"]}">{value:,}</text>'
        for i, (label, value) in enumerate(rows))
    return card("GitHub Stats", body, 195)


def top_languages(user):
    """[(name, color, share of the languages shown)], biggest first."""
    sizes, colors = Counter(), {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            if name not in HIDDEN:
                sizes[name] += e["size"]
                colors[name] = e["node"]["color"] or T["muted"]
    top = sizes.most_common(TOP)
    total = sum(size for _, size in top)
    return [(name, colors[name], size / total) for name, size in top]


def langs_card(langs):
    if not langs:
        return card("Top Languages", f'<text x="{PAD}" y="68" fill="{T["muted"]}">No language data yet</text>', 90)
    bar, legend, x = [], [], PAD
    for i, (name, color, share) in enumerate(langs):
        width = share * (W - 2 * PAD)
        bar.append(f'<rect x="{x:.2f}" y="54" width="{width:.2f}" height="10" fill="{color}"/>')
        x += width
        lx, ly = PAD + i % 2 * 230, 92 + i // 2 * 26
        legend.append(f'<circle cx="{lx + 5}" cy="{ly - 5}" r="5" fill="{color}"/>'
                      f'<text x="{lx + 18}" y="{ly}" fill="{T["text"]}">{escape(name)} '
                      f'<tspan fill="{T["muted"]}">{share:.1%}</tspan></text>')
    body = (f'<clipPath id="b"><rect x="{PAD}" y="54" width="{W - 2 * PAD}" height="10" rx="5"/></clipPath>\n'
            f'<g clip-path="url(#b)">{"".join(bar)}</g>\n' + "\n".join(legend))
    return card("Top Languages", body, 92 + (len(langs) - 1) // 2 * 26 + 24)


def main():
    user = fetch(USER, QUERY)
    langs = top_languages(user)
    # self-check: shares cover the whole bar, both cards are valid XML
    assert not langs or abs(sum(share for *_, share in langs) - 1) < 1e-9
    cards = {"stats": stats_card(user), "langs": langs_card(langs)}
    for svg in cards.values():
        ET.fromstring(svg)
    ET.fromstring(langs_card([]))
    OUT.mkdir(exist_ok=True)
    for name, svg in cards.items():
        (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
    print("wrote stats.svg and langs.svg:", ", ".join(f"{n} {s:.1%}" for n, _, s in langs))


if __name__ == "__main__":
    main()
