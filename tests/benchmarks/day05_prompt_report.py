"""Render reviewable synthetic prompt evidence; never calls a generation service."""
import json
import re
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/development"
NOTES = {
    "technical_discovery": ("Effort duration, both technologies, discovery wording and its backward discourse link replace generic labels.", "No successful connection is stated. The omitted effort actor remains unknown; the link proves no causality."),
    "unresolved": ("Attempt and unresolved result survive as separate exact clauses with the original but connector.", "No subsequent fix or emotional reaction is supplied."),
    "emotion_progression": ("Both feelings retain actor, yesterday/today wording and past/present scope.", "The extractor does not resolve a global emotional timeline; source chronology governs."),
    "third_party": ("Full pride evidence, author actor and teammate target replace the truncated emotion hint.", "The accomplishment belongs to the teammate. The author’s role in it is not supplied."),
    "reaction": ("Effort, stated successful outcome and smiling reaction remain observable evidence without a new emotion label.", "Smiling does not establish relief or explain why the person smiled; When is not a recognized link."),
    "neutral": ("Topic, terms, input-style and educational opening/ending prescriptions are omitted; the original explanation is sufficient.", "A one-sentence technical observation supplies no project or personal journey."),
    "opinion": ("The exact professional position replaces a generic opinion intent and fixed ending.", "The opinion is the author’s claim, not independently established fact; before is a bounded clause boundary."),
    "sparse": ("The approach instruction and generic narrative are omitted; source and explicit requirements remain.", "Docker alone has insufficient context. This six-character selector probe is below the public API minimum of ten characters."),
    "preferences": ("The full source retains the concise/technical/no-hashtags/no-closing-question requirements; no inferred structure is added.", "The API style enum is unchanged: Practical is valid. Fine-grained preferences live in the source, not new API fields."),
    "hypothetical": ("Generic topic/terms/style and general direction are omitted; no invented experience fills the gap.", "Batch 1 does not recognize experiment as an event family. Possible future wording survives only in the unchanged source."),
    "reported": ("Reported colleague emotion retains she and reported status; author concern retains I separately.", "She is not resolved to a named person. Reported excitement is not the author’s feeling."),
    "negated": ("Negated pride is now transmitted with its exact evidence and target, without an affirmative author-tone hint.", "Not proud does not establish shame or disappointment."),
    "chronology": ("Current success and historical failure keep now/yesterday and present/past qualifiers.", "Mention order is not event order. The selector does not invent a causal graph."),
    "after": ("Successful and failed clauses keep the original after connector and selected-clause reference.", "The preceding_evidence reference means preceding mention, not an earlier real-world event. After supplies the temporal relationship."),
    "uncertain": ("Negated failure retains uncertain outcome instead of vanishing or becoming a success claim.", "Never failed is insufficient evidence that a connection succeeded."),
    "future_recognized": ("Recognized future intention retains possible certainty and next-week/future qualifiers.", "Trying is an intention, not a completed action or successful result."),
    "quoted_object": ("Attempt preserves the quoted service-name object and unresolved result, connected by the original but.", "A quoted object is not automatically reported speech. No resolution is stated."),
}


def block(language, value):
    return f"```{language}\n{value}\n```\n"


def render():
    before = json.loads((DOCS / "day-05-batch-2-before.json").read_text(encoding="utf-8"))
    after = json.loads((DOCS / "day-05-batch-2-after.json").read_text(encoding="utf-8"))
    output = ["# Day 5 Batch 2 — actual prompt comparison\n",
              "Synthetic inputs; complete actual builder outputs, not generated posts. Both writers are captured, including identical pairs. Raw profiles, prompt pairs, counts and per-case median/p95 timings are retained in [before](day-05-batch-2-before.json) and [after](day-05-batch-2-after.json). The before builder was copied from the working Batch 1 implementation before editing; it is not reconstructed from memory.\n",
              "Counts are Unicode characters, not provider tokens. Context count is serialized context only (zero when omitted); total includes system plus human. Timings build both prompt candidates; counts below describe the primary candidate. Alternative counts are in the JSON. Each case uses 100 warm runs in sequential network-disabled Docker containers, 2 CPU quota and 512 MiB limit, with tracing disabled and the existing test network guard. These are short local measurements, not a speed or writing-quality claim.\n",
              "| Case | System before/after | Human before/after | Total delta | Context before/after | Prompt median ms before/after | NLP + prompt median ms before/after |\n|---|---:|---:|---:|---:|---:|---:|\n"]
    for old, new in zip(before["cases"], after["cases"], strict=True):
        assert (old["source"], old["style"]) == (new["source"], new["style"])
        x, y = old["sizes"][0], new["sizes"][0]
        output.append(f'| {new["name"]} | {x["system"]}/{y["system"]} | {x["human"]}/{y["human"]} | {y["total"]-x["total"]:+} | {x["context"]}/{y["context"]} | {old["timing"]["prompt"]["median_ms"]:.4f}/{new["timing"]["prompt"]["median_ms"]:.4f} | {old["timing"]["nlp_and_prompt"]["median_ms"]:.4f}/{new["timing"]["nlp_and_prompt"]["median_ms"]:.4f} |\n')
    output.append(f'\nMean primary total characters: {mean(c["sizes"][0]["total"] for c in before["cases"]):.1f} before, {mean(c["sizes"][0]["total"] for c in after["cases"]):.1f} after. Rich evidence costs characters; no character limit or provider token estimate was used to hide this cost.\n')
    for old, new in zip(before["cases"], after["cases"], strict=True):
        reason, ambiguity = NOTES[new["name"]]
        output.extend([f'\n## {new["name"]}\n', f'Change and reason: {reason}\n',
                       "Removed where present: ranked topic, duplicate technology terms, label-only experience/intent lists, input-style measurements, generic missing-context/approach directives, fixed opening and ending categories. Signals sharing a source span use one evidence clause; attribution fields deliberately repeat short source values to make qualification explicit.\n",
                       f'Remaining ambiguity: {ambiguity}\n',
                       "### Existing extracted information\n",
                       block("json", json.dumps({k: old["profile"].get(k) for k in ("status", "primary_topic", "entities", "intents", "experiences", "emotions", "narrative_plan")}, ensure_ascii=False, indent=2)),
                       "### Previous prompt context\n", block("json", json.dumps(old["context"], ensure_ascii=False, indent=2)),
                       "### Updated selected context\n", block("json", json.dumps(new["context"], ensure_ascii=False, indent=2))])
        for label, row in [("Previous", old), ("Updated", new)]:
            for side, prompt in zip(("primary", "alternative"), row["prompts"], strict=True):
                output.extend([f'### {label} {side}: complete system\n', block("text", prompt["system"]),
                               f'### {label} {side}: complete human\n', block("json", prompt["user"])])
    rendered = re.sub(r"\|\n\n(?=\|)", "|\n", "\n".join(output))
    (DOCS / "day-05-batch-2-prompts.md").write_text(rendered, encoding="utf-8")
    learning = DOCS / "day-05-batch-2-learning.md"
    code = (ROOT / "backend/services/prompt_service.py").read_text(encoding="utf-8").rstrip()
    replacement = "<!-- PRODUCTION_CODE_START -->\n\n" + block("python", code) + "\n<!-- PRODUCTION_CODE_END -->"
    learning.write_text(re.sub(r"<!-- PRODUCTION_CODE_START -->.*?<!-- PRODUCTION_CODE_END -->",
                              lambda _: replacement, learning.read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")


if __name__ == "__main__":
    render()
