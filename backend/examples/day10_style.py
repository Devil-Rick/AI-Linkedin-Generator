"""Synthetic professional samples. Run with python -m backend.examples.day10_style."""
from backend.services.writing_style import analyze_samples

DIRECT = [
    """The API slowed down when two workers updated the same PostgreSQL row.
The trace showed a lock wait on every retry.

The fix moves the network request outside the transaction.
The fix also checks the version before writing the result.
A concurrent edit now returns a conflict instead of overwriting the latest value.""",
    """Docker Compose starts the database before the migration container runs.
A health check waits for PostgreSQL to accept connections.

The migration applies each pending change in order.
The API starts only after the migration exits successfully.
A failed migration leaves the previous schema available for inspection and keeps the new application offline.""",
]
STORIES = [
    """I thought the demo was ready. Then I tried it on a borrowed laptop and watched the screen go blank.

I’d tested every button on my own machine, but I hadn't tried a fresh account. Now I start rehearsals with an empty workspace.

What do you check before a demo?""",
    """My first code review took an entire afternoon. I kept rewriting each comment because I didn't want to sound harsh.

A teammate showed me how to ask about the decision behind a change. I'm still practicing that habit, and our conversations feel easier.

How do you approach a difficult review?""",
]
GROUPS = {"A": DIRECT, "B": STORIES, "C": [DIRECT[0], STORIES[0]],
          "limited": [DIRECT[0], DIRECT[0] + " ", "Short note.", ""]}


if __name__ == "__main__":
    for label, samples in GROUPS.items():
        result = analyze_samples(samples)
        print(label, result["status"], [r["status"] for r in result["samples"]])
        for row in result["samples"]:
            if m := row.get("metrics"):
                print(m["word_count"], m["sentence_count"], m["paragraph_words"],
                      round(m["average_sentence_length"], 2), round(m["sentence_length_sd"], 2),
                      round(m["per_100_words"]["first_person"], 2), m["technical_mentions"],
                      round(m["lexical_diversity"], 3))
        print(result["aggregate"]["numeric"]["word_count"])
        print(result["aggregate"]["patterns"]["closing_question"])
        print([s["explanation"] for s in result["suggestions"]])
