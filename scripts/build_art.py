"""Build the skills, project, and footer SVGs. Edit the banner in assets/moon-knight-hero.svg."""
from pathlib import Path
from xml.sax.saxutils import escape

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


# The five phases are decorative markers for the Markdown skill headings.
phases = [
    ("waxing-crescent", "M21 6a10 10 0 0 1 0 20Q33 16 21 6Z"),
    ("first-quarter", "M21 6a10 10 0 0 1 0 20Z"),
    ("full-moon", "M21 6a10 10 0 1 1 0 20 10 10 0 1 1 0-20Z"),
    ("last-quarter", "M21 6a10 10 0 0 0 0 20Z"),
    ("waning-crescent", "M21 6a10 10 0 0 0 0 20Q9 16 21 6Z"),
]
for phase, lit_face in phases:
    write(f"skills-{phase}.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" width="42" height="32" viewBox="0 0 42 32">
<defs>
  <pattern id="ink-dots" width="2.5" height="2.5" patternUnits="userSpaceOnUse">
    <circle cx=".8" cy=".8" r=".42" fill="#35233d"/>
  </pattern>
</defs>
<path d="M5 .5h36.5V27L37 31.5H.5V5Z" fill="#130e18" stroke="#64476c"/>
<path d="M1 23L14 3h17L9 31H1ZM31 30l10-13v9l-4 4Z" fill="#332039"/>
<circle cx="21" cy="16" r="12.25" fill="#201427" stroke="#87608a" stroke-width=".65"/>
<circle cx="21" cy="16" r="10" fill="#3c2747" stroke="#b994b5" stroke-width=".55"/>
<path d="{lit_face}" fill="{INK}"/>
<path d="{lit_face}" fill="url(#ink-dots)" opacity=".6"/>
</svg>
''')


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
