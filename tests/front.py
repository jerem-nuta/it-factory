"""2.5g: the screens are TypeScript and React. The tests that read their source find it here, whatever file a part now lives in."""

import pathlib

FRONT = pathlib.Path(__file__).resolve().parents[1] / "frontend"
SRC = FRONT / "src"
MADE = {"core/answers.ts"}  # written from the API by a tool, not by hand


def files():
    """Every TypeScript file of the screens, by its path under src/."""
    return {p.relative_to(SRC).as_posix(): p for p in sorted([*SRC.rglob("*.ts"), *SRC.rglob("*.tsx")]) if p.relative_to(SRC).as_posix() not in MADE}


def src(name: str) -> str:
    """One file, by its path under src/ without the extension: src("app/Shell"), src("demo-shim")."""
    for ext in (".ts", ".tsx"):
        p = SRC / (name + ext)
        if p.exists():
            return p.read_text(encoding="utf-8")
    raise FileNotFoundError(name)


def every() -> str:
    """All of them together, for a word that must be somewhere."""
    return "\n".join(p.read_text(encoding="utf-8") for p in files().values())
