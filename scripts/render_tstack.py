"""Render the two shipping skills without changing Theo's snapshot."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vendor/tstack/skills"
PACK = ROOT / "packs/tstack/skills"


def render():
    rendered = {}
    for name, gate, policy in (
        ("full-send", "5. **Merge:**", "review.md"),
        ("full-stop", "5. **Stop at the gate:**", "../full-send/review.md"),
    ):
        text = (SOURCE / name / "SKILL.md").read_text()
        step = "3. **Open the PR:**"
        if text.count(step) != 1 or text.count(gate) != 1 or text.index(step) > text.index(gate):
            raise ValueError(f"Review the upstream {name} workflow before rebuilding")
        text = text.replace(step, f"   Follow [independent review]({policy}) before opening the PR.\n{step}")
        rendered[name] = text.replace(
            gate, "   Require independent approval of the final diff after any fixes or rebase.\n" + gate
        )
    return rendered


if __name__ == "__main__":
    for name, text in render().items():
        (PACK / name / "SKILL.md").write_text(text)
