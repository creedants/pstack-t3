"""Render the two connected shipping skills without changing Theo's snapshot."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vendor/tstack/skills"
PACK = ROOT / "packs/tstack/skills"


def render():
    send = (SOURCE / "full-send/SKILL.md").read_text()
    stop = (SOURCE / "full-stop/SKILL.md").read_text()
    step = "Use the `sol-loop` skill to verify changes."
    gate = "- Required checks are green."
    if send.count(step) != 1 or send.count(gate) != 1 or "../full-send/SKILL.md" not in stop:
        raise ValueError("Review the upstream full-send and full-stop workflow before rebuilding")
    send = send.replace(step, "Follow [independent review](review.md) for this diff.")
    send = send.replace(gate, "- Independent review approved the final diff.\n" + gate)
    # Keep full-stop here so relative links resolve to the adapted full-send.
    return {"full-send": send, "full-stop": stop}


if __name__ == "__main__":
    for name, text in render().items():
        (PACK / name / "SKILL.md").write_text(text)
