"""Generate original, local room illustrations (not photographs or listing evidence)."""

from pathlib import Path

PALETTES = [
    ("#e8dece", "#cad4c0", "#45624c", "#dbb88f"),
    ("#e7ded4", "#d9bec0", "#886966", "#d9bda0"),
    ("#e1e6e2", "#b9c9d3", "#526e7c", "#c7b79c"),
    ("#ece2d1", "#d9cea7", "#6b7657", "#d5b593"),
]


def generate():
    assets = Path(__file__).resolve().parents[1] / "assets"
    assets.mkdir(exist_ok=True)
    for index, (wall, bedding, accent, wood) in enumerate(PALETTES):
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 420" role="img" aria-label="Illustration of a student room, not a property photograph">
<defs><linearGradient id="light" x2="0" y2="1"><stop stop-color="{wall}"/><stop offset="1" stop-color="#f6f1e7"/></linearGradient></defs>
<rect width="800" height="420" fill="url(#light)"/><path d="M0 330h800v90H0z" fill="{wood}"/>
<path d="M0 330h800M0 375h800M200 330v90M500 330v90" stroke="#fff" stroke-opacity=".18"/>
<rect x="510" y="54" width="190" height="200" rx="2" fill="#fff9ee"/><rect x="520" y="64" width="170" height="180" fill="#c5d9d2"/>
<path d="M520 205q40-65 80-20t90-38v97H520" fill="#a6bba1"/><path d="M605 64v180M520 150h170" stroke="#fff9ee" stroke-width="8"/>
<path d="M490 45h28v225h-28M700 45h28v225h-28" fill="{bedding}"/>
<rect x="70" y="182" width="310" height="149" rx="8" fill="{accent}"/><rect x="59" y="244" width="335" height="101" rx="13" fill="#faf4e9"/>
<rect x="65" y="271" width="326" height="70" rx="7" fill="{bedding}"/><rect x="80" y="214" width="108" height="53" rx="12" fill="#fcf9f0"/>
<rect x="207" y="214" width="108" height="53" rx="12" fill="#f6efe1"/><path d="M274 273h67v66h-67" fill="{accent}" opacity=".55"/>
<path d="M76 343v28M378 343v28" stroke="{accent}" stroke-width="9"/>
<rect x="445" y="275" width="267" height="13" rx="4" fill="{accent}"/><path d="M461 288v79M698 288v79" stroke="{accent}" stroke-width="8"/>
<rect x="480" y="240" width="60" height="35" rx="4" fill="#b19879"/><path d="M485 240h50" stroke="#f0e4cc" stroke-width="5"/>
<rect x="561" y="231" width="54" height="40" rx="3" fill="#d9d7c9"/><path d="M557 271h62" stroke="{accent}" stroke-width="5"/>
<path d="M658 278v-62m-19 0h38l-8-29h-22z" fill="{accent}"/>
<rect x="107" y="60" width="95" height="90" fill="#fcf9f0"/><path d="M124 130l26-48 33 48z" fill="{bedding}"/><circle cx="177" cy="82" r="9" fill="{wood}"/>
<path d="M735 344h40l-7 42h-26z" fill="#b78b6f"/><path d="M755 347v-82m0 45q-43-20-31-42 33 3 31 42m0 18q39-31 35-51-31 0-35 51" fill="#6b8668"/>
<ellipse cx="410" cy="397" rx="205" ry="15" fill="#eee5d2" opacity=".65"/>
</svg>'''
        (assets / f"room_{index}.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    generate()
