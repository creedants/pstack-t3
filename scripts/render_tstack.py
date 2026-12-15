"""Render the adapted skills without changing Theo's snapshot."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vendor/tstack/skills"
PACK = ROOT / "packs/tstack/skills"

# Safeguards the pack keeps even when upstream drops them. Each is inserted
# after an anchor line that must occur exactly once in the upstream skill.
AUTO_MERGE_BLOCKER = (
    "  Report these changes. If you cannot prevent automatic merging, stop and\n"
    "  report the blocker before proceeding.\n"
)
REVIEW_FREEZE = "Do not edit scoped files while review runs.\n"
SAFEGUARDS = {
    "full-stop": ("  from any merge queue before starting and before each push.\n", AUTO_MERGE_BLOCKER),
    "sol-loop": ("model. One reviewer at a time; it must not start subagents.\n", REVIEW_FREEZE),
}


def insert_after(name, text, anchor, addition):
    if text.count(anchor) != 1:
        raise ValueError(f"Review the upstream {name} workflow before rebuilding")
    return text.replace(anchor, anchor + addition)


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
    for name, (anchor, addition) in SAFEGUARDS.items():
        text = rendered.get(name) or (SOURCE / name / "SKILL.md").read_text()
        rendered[name] = insert_after(name, text, anchor, addition)
    return rendered


if __name__ == "__main__":
    for name, text in render().items():
        # A linked skill points into the snapshot; replace the link, never write through it.
        if (PACK / name).is_symlink():
            (PACK / name).unlink()
        (PACK / name).mkdir(exist_ok=True)
        (PACK / name / "SKILL.md").write_text(text)
