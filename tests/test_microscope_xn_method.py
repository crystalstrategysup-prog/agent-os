"""The chat-facing Microscope method must remain progressive, evidence-led and proportionate."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_canonical_method_defines_unbounded_visual_magnification_separately_from_depth():
    method = (ROOT / "docs/CRYSTAL_MICROSCOPE.md").read_text()
    assert "Progressive visual magnification ×N" in method
    assert "N has no" in method
    assert "Keep ×N separate from investigation evidence depth 1–5" in method
    assert "not capped at ×4" in (ROOT / "docs/PROCESS.md").read_text()


def test_method_tracks_product_speed_and_delivery_velocity_as_separate_measures():
    method = (ROOT / "docs/CRYSTAL_MICROSCOPE.md").read_text()
    assert "product-path latency/throughput" in method
    assert "delivery velocity" in method
    assert "Do not combine these into one score" in method
    assert "show UNKNOWN rather" in method


def test_method_requires_evidence_backed_remove_replace_or_retain_decision():
    method = (ROOT / "docs/CRYSTAL_MICROSCOPE.md").read_text()
    assert "Find excess complexity and choose removal or replacement" in method
    assert "Needed capability, poor mechanism" in method
    assert "Necessary complexity" in method
    assert "Never remove a required control" in method
    assert "dynamic/external" in method


def test_random_actions_are_prohibited_without_question_prediction_and_stop_condition():
    method = (ROOT / "docs/CRYSTAL_MICROSCOPE.md").read_text()
    assert "Do not issue random commands" in method
    assert "predicted" in method and "stop condition" in method
    assert "original identity" in method


def test_normative_mirrors_and_skill_summaries_carry_the_same_method():
    canonical = (ROOT / "docs/CRYSTAL_MICROSCOPE.md").read_bytes()
    assert canonical == (ROOT / "src/agent_os/resources/docs/CRYSTAL_MICROSCOPE.md").read_bytes()
    assert canonical == (ROOT / "src/agent_os/resources/skills/crystal-microscope/references/CRYSTAL_MICROSCOPE.md").read_bytes()
    process = (ROOT / "docs/PROCESS.md").read_bytes()
    assert process == (ROOT / "src/agent_os/resources/docs/PROCESS.md").read_bytes()
    for rel in (
        "src/agent_os/resources/skills/crystal-microscope/SKILL.md",
        "src/agent_os/resources/skills/agentos-architecture-planning/SKILL.md",
        "src/agent_os/resources/skills/agentos-documentation-planning/SKILL.md",
        "src/agent_os/resources/skills/agentos-work/SKILL.md",
    ):
        text = (ROOT / rel).read_text()
        assert "×N" in text, rel
