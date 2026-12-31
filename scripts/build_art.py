"""Build all original, self-contained Midnight Protocol SVG artwork."""
from pathlib import Path
from xml.sax.saxutils import escape
import random

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)
BG = "#0b0910"
INK = "#f4f0eb"
VIOLET = "#8f59ff"
MUTED = "#c3b6d3"
MONO = "ui-monospace, SFMono-Regular, Consolas, Liberation Mono, monospace"
SANS = "Arial, Helvetica, sans-serif"


def svg(w, h, title, desc, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>
<style>
@media (prefers-reduced-motion: reduce) {{ .motion {{ display:none }} }}
</style>
<defs>
 <pattern id="halftone" width="6" height="6" patternUnits="userSpaceOnUse"><circle cx="1.4" cy="1.4" r="0.9" fill="#09070e" opacity=".38"/></pattern>
 <pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><path d="M0 0V7" stroke="#d3baff" opacity=".12" stroke-width="2"/></pattern>
 <linearGradient id="moon" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#a778ff"/><stop offset=".45" stop-color="#6834d4"/><stop offset="1" stop-color="#31117f"/></linearGradient>
 <linearGradient id="panel"><stop stop-color="#0d0a12"/><stop offset="1" stop-color="#201335"/></linearGradient>
</defs>
{body}
</svg>'''


def write(name, body):
    (ASSETS / name).write_text(body, encoding="utf-8")


def txt(x, y, value, size=16, color=INK, family=MONO, weight=400, extra=""):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="{family}" font-size="{size}" font-weight="{weight}" {extra}>{escape(value)}</text>'


def skyline(seed, start, end, floor, color, lo, hi):
    rng = random.Random(seed)
    out = []
    x = start
    while x < end:
        w = rng.randint(23, 59)
        h = rng.randint(lo, hi)
        y = floor-h
        out.append(f'<path d="M{x} {floor}V{y+10}h{w//3}v-10h{w-w//3}V{floor}Z" fill="{color}"/>')
        if rng.random() < .22:
            out.append(f'<path d="M{x+w*.63} {y}v-21" stroke="{color}" stroke-width="3"/>')
        for wy in range(y+19, floor-7, 13):
            for wx in range(x+6, x+w-5, 10):
                if rng.random() < .34:
                    out.append(f'<rect x="{wx}" y="{wy}" width="3" height="5" fill="#d0b5ff" opacity=".24"/>')
        x += w+4
    return "".join(out)


# Art is original: moon, angular skyline, halftone ink and an abstract lunar seal.
rng = random.Random(23)
craters = "".join(f'<ellipse cx="{rng.randrange(555,854)}" cy="{rng.randrange(8,325)}" rx="{rng.randrange(9,60)}" ry="{rng.randrange(3,20)}" transform="rotate({rng.randrange(-40,40)} 704 157)" fill="#210c4f" opacity="{rng.uniform(.12,.36):.2f}"/>' for _ in range(52))
stars = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#f4f0eb" opacity=".55"/>' for x,y,r in [(474,42,1.5),(529,12,1),(838,32,1.7),(868,77,1.1),(505,100,1),(863,151,1.2),(475,141,1),(596,24,1)])
hero = f'''
<defs><clipPath id="lunar"><circle cx="698" cy="163" r="151"/></clipPath><clipPath id="scene"><path d="M515 0H900V350H437Z"/></clipPath></defs>
<rect width="900" height="350" fill="{BG}"/>
<g clip-path="url(#scene)">
<rect x="421" width="479" height="350" fill="#100b1a"/><rect x="421" width="479" height="350" fill="url(#hatch)"/>
{stars}
<circle cx="698" cy="163" r="151" fill="url(#moon)"/>
<g clip-path="url(#lunar)">{craters}<rect x="545" y="9" width="307" height="307" fill="url(#halftone)"/>
<g class="motion" opacity=".55">
<path d="M480 108l100-12 81 7 60-9 87 6 82-9 130 12v20l-113-9-109 17-110-10-110 7-98-7zM454 212l150-14 93 9 73-9 95 8 143-15v15l-120 22-114-5-135 11-110-8-75 9z" fill="#1b1037">
<animateTransform attributeName="transform" type="translate" values="-30 0;30 0;-30 0" dur="20s" repeatCount="indefinite"/>
</path></g></g>
<circle cx="698" cy="163" r="158" fill="none" stroke="#a879ff" stroke-width="1" stroke-dasharray="2 7" opacity=".5"/>
{skyline(14,445,924,313,"#211337",30,116)}
{skyline(9,477,924,342,"#0a080d",45,145)}
<path d="M802 350V252l67-56 31 20v134ZM432 350l115-71 109 30 142-25 102 42v24Z" fill="#070609"/>
<path d="M437 349l110-70 109 30 142-25 102 42" fill="none" stroke="#9b73db" opacity=".53" stroke-width="2"/>
<g class="motion"><path d="M519 42l31 12" stroke="#ded0ff" stroke-width="1.5" stroke-linecap="round" opacity="0">
<animate attributeName="opacity" values="0;0;1;0;0" keyTimes="0;.55;.62;.73;1" dur="12s" repeatCount="indefinite"/>
<animateTransform attributeName="transform" type="translate" values="0 0;0 0;56 21;130 48;130 48" keyTimes="0;.55;.62;.73;1" dur="12s" repeatCount="indefinite"/>
</path></g>
</g>
<path d="M0 0H518L438 350H0Z" fill="#0b0910"/>
<path d="M518 0L438 350" stroke="#955fff" stroke-width="2"/>
<path d="M506 0L426 350" stroke="#302042" stroke-width="1"/>
<path d="M22 22h17M22 22v17M878 22h-17M878 22v17M22 328h17M22 328v-17M878 328h-17M878 328v-17" stroke="#ac85ff" stroke-width="1.5" fill="none"/>
<g transform="translate(40 44)"><circle cx="14" cy="14" r="13" fill="none" stroke="#ad88ff"/><path d="M17 3a11 11 0 1 0 8 16A12 12 0 0 1 17 3" fill="#ad88ff"/>{txt(37,19,"MIDNIGHT PROTOCOL",15,VIOLET,MONO,700,'letter-spacing="2"')}</g>
{txt(38,145,"ANISH",78,INK,SANS,900,'letter-spacing="-3"')}
{txt(38,210,"CHOUDHARY",54,INK,SANS,900,'letter-spacing="-2.1"')}
<path d="M40 230H383" stroke="#7143c8" stroke-width="2"/>
{txt(40,258,"SOFTWARE ENGINEERING",17,INK,MONO,700,'letter-spacing="1"')}
{txt(40,283,"BACKEND SYSTEMS / APPLIED AI",15,MUTED,MONO,400)}
{txt(40,320,"Building systems after dark.",15,"#b58eff",MONO)}
'''
write("hero.svg",svg(900,350,"Anish Choudhary — Midnight Protocol","Original violet moon, dark city skyline, drifting clouds and monochrome typography.",hero))

# Three original editorial cards with project-specific technical illustrations.
projects = [
 ("cyberrecon.svg","CyberRecon","Multi-agent cybersecurity investigation","Evidence correlation · MITRE ATT&CK · RAG","PYTHON / ADK / CREWAI / FASTAPI", "CyberRecon AI investigation case file", "network"),
 ("flood.svg","Flood Detection","Spatiotemporal flood intelligence","Satellite imagery · terrain · predictive models","PYTORCH / SENTINEL / GEO DATA","Flood detection research case file","flood"),
 ("outreachos.svg","OutreachOS","Full-stack email automation","Persistent scheduling · retries · rate limiting","NODE.JS / BULLMQ / REDIS / POSTGRESQL","OutreachOS engineering case file","mail")
]
for i,(name,title,subtitle,detail,stack,alt,kind) in enumerate(projects,1):
    ornament = ""
    if kind=="network":
        pts=[(690,46),(760,33),(816,62),(815,108),(756,128),(680,105)]
        ornament='<circle cx="752" cy="81" r="61" stroke="#8860d4" stroke-dasharray="3 5" fill="none"/><circle cx="752" cy="81" r="24" fill="#372065" stroke="#c5a4ff" stroke-width="2"/>'
        for x,y in pts:
            ornament+=f'<path d="M752 81L{x} {y}" stroke="#b795ff" stroke-width="1.4"/><rect x="{x-6}" y="{y-6}" width="12" height="12" rx="2" fill="#0b0910" stroke="#d7c2ff"/>'
        ornament+='<path d="M743 81l6 6 13-13" stroke="#f4f0eb" stroke-width="3" fill="none"/>'
    elif kind=="flood":
        for k in range(7):
            ornament+=f'<path d="M639 {40+k*12}Q690 {15+k*18} 720 {42+k*12}T862 {35+k*13}" fill="none" stroke="#b58aff" opacity="{.22+k*.08:.2f}" stroke-width="1.5"/>'
        ornament+='<path d="M651 126q30-55 58-47t55-17q19-17 39 5t50 39l-9 29H651Z" fill="#7c45d8" opacity=".66"/><path d="M651 126q30-55 58-47t55-17q19-17 39 5t50 39" stroke="#ddcdff" stroke-width="2" fill="none"/><circle cx="764" cy="62" r="6" fill="#f4f0eb"/>'
    else:
        ornament='<path d="M645 48h45m-38 12h27m-38 70h43" stroke="#ab80f6" stroke-width="2" stroke-dasharray="7 4"/><rect x="695" y="40" width="102" height="70" rx="4" fill="#35205b" stroke="#d7c2ff" stroke-width="2"/><path d="M697 42l49 37 49-37m-98 66 36-34m62 34-36-34" fill="none" stroke="#d7c2ff" stroke-width="2"/><path d="M797 75h38v-28m0 28v33m0-61h21m-21 61h21" fill="none" stroke="#b387ff" stroke-width="2"/><circle cx="857" cy="47" r="6" fill="#a779ff"/><circle cx="857" cy="108" r="6" fill="#a779ff"/>'
    card=f'''
    <rect x="1" y="1" width="898" height="160" rx="5" fill="url(#panel)" stroke="#513777"/>
    <path d="M650 1H899V161H600Z" fill="#201332"/><path d="M650 1H899V161H600Z" fill="url(#hatch)"/>
    <path d="M650 1L600 161" stroke="#7048ad" stroke-width="1"/>
    <path d="M1 1h6v160H1Z" fill="#8f59ff"/>
    {txt(25,25,"CASE FILE / 0"+str(i),12,"#bd99ff",MONO,700,'letter-spacing="2"')}
    {txt(24,66,title,38,INK,SANS,800,'letter-spacing="-1"')}
    {txt(25,93,subtitle,19,INK,SANS,500)}
    {txt(25,116,detail,14,MUTED,SANS)}
    {txt(25,143,stack,12,"#c3a4ff",MONO,700)}
    {ornament}
    <path d="M874 14h12v12m0-12-15 15" stroke="#c3a4ff" fill="none" stroke-width="1.5"/>
    '''
    write(name,svg(900,162,alt,subtitle+". "+detail+". "+stack,card))

footer=f'''<rect width="900" height="72" rx="4" fill="{BG}"/><path d="M20 36H366M534 36H880" stroke="#523481" stroke-width="1"/>
<circle cx="450" cy="36" r="24" fill="none" stroke="#7c4abd" stroke-dasharray="2 5"/>
<path d="M454 18a19 19 0 1 0 16 27 20 20 0 0 1-16-27" fill="#c6a6ff"/>
<g class="motion" transform="translate(450 36)"><circle cx="24" cy="0" r="2" fill="#f4f0eb"><animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="9s" repeatCount="indefinite"/></circle></g>
{txt(356,31,"END OF",10,MUTED,MONO,400,'text-anchor="end" letter-spacing="2"')}{txt(544,31,"TRANSMISSION",10,MUTED,MONO,400,'letter-spacing="2"')}'''
write("footer.svg",svg(900,72,"End of transmission","A small violet crescent moon seal.",footer))
