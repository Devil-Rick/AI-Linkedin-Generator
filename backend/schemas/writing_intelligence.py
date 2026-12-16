"""Internal analysis contract. Offsets count Python Unicode code points, end exclusive."""
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class EvidenceIntegrityError(RuntimeError):
    """An internal analysis defect; never include source text in the message."""


class Span(BaseModel):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str


class Keyword(BaseModel):
    text: str
    rank_score: int
    occurrences: list[Span]


class Entity(BaseModel):
    kind: Literal["technology", "number"]
    evidence: Span


class Signal(BaseModel):
    label: str
    evidence: Span
    sentence_index: int = Field(ge=0)
    rule: str
    actor: Span | None = None
    target: Span | None = None
    temporal: Span | None = None
    certainty: Literal["asserted", "possible", "hypothetical", "reported", "negated"] = "asserted"
    temporal_scope: Literal["past", "present", "future", "unspecified"] = "unspecified"
    outcome_state: Literal["successful", "failed", "unresolved", "uncertain"] | None = None
    related_event: int | None = Field(default=None, ge=0)
    connector: Span | None = None


class Emotion(Signal):
    basis: Literal["explicit", "inferred"]
    tense: Literal["past", "present", "unspecified"]

    def author_emotion(self) -> bool:
        """Only an affirmative, unreported first-person feeling may guide author tone."""
        return (self.certainty == "asserted" and self.actor is not None
                and self.actor.text.casefold() in {"i", "we"})


class LinguisticFeatures(BaseModel):
    word_count: int
    sentence_lengths: list[int]
    sentence_count: int
    average_sentence_length: float | None
    sentence_length_sd: float | None
    paragraphs: int
    first_person: int
    second_person: int
    third_person: int
    contractions: int
    questions: int
    exclamations: int
    technical_mentions: int
    lexical_diversity: float | None


class Direction(BaseModel):
    strategy: str
    opening: str
    ending: str
    rationale: str
    sentence_indices: list[int]


class NarrativePlan(BaseModel):
    primary: Direction
    alternative: Direction | None
    missing_context: list[str]
    emotion_guidance: Literal["preserve_explicit_in_order", "suggest_tone_only", "unspecified"]


class WritingIntelligenceProfile(BaseModel):
    source: str
    tokens: list[Span]
    sentences: list[Span]
    keywords: list[Keyword]
    entities: list[Entity]
    primary_topic: Span | None
    secondary_topics: list[Span]
    status: Literal["analyzed", "insufficient_context"]
    emotions: list[Emotion] = Field(default_factory=list)
    intents: list[Signal] = Field(default_factory=list)
    experiences: list[Signal] = Field(default_factory=list)
    linguistic_features: LinguisticFeatures | None = None
    style_signals: list[Signal] = Field(default_factory=list)
    narrative_plan: NarrativePlan | None = None

    @model_validator(mode="after")
    def check_evidence(self):
        spans = [*self.tokens, *self.sentences, *self.secondary_topics]
        if self.primary_topic:
            spans.append(self.primary_topic)
        spans.extend(entity.evidence for entity in self.entities)
        if self.narrative_plan:
            for direction in (self.narrative_plan.primary, self.narrative_plan.alternative):
                if direction and any(not 0 <= i < len(self.sentences) for i in direction.sentence_indices):
                    raise EvidenceIntegrityError("Invalid narrative sentence reference")
        for signal in (*self.style_signals, *self.emotions, *self.intents, *self.experiences):
            if signal.sentence_index >= len(self.sentences):
                raise EvidenceIntegrityError("Invalid sentence reference")
            sentence = self.sentences[signal.sentence_index]
            if not sentence.start <= signal.evidence.start < signal.evidence.end <= sentence.end:
                raise EvidenceIntegrityError("Signal outside referenced sentence")
            spans.append(signal.evidence)
            for detail in (signal.actor, signal.target, signal.temporal):
                if detail is not None:
                    if not signal.evidence.start <= detail.start < detail.end <= signal.evidence.end:
                        raise EvidenceIntegrityError("Signal detail outside its evidence")
                    spans.append(detail)
            if signal.connector is not None:
                spans.append(signal.connector)
        for index, signal in enumerate(self.experiences):
            if signal.related_event is not None and not signal.related_event < index:
                raise EvidenceIntegrityError("Invalid preceding event reference")
        for keyword in self.keywords:
            spans.extend(keyword.occurrences)
        for span in spans:
            if not (0 <= span.start < span.end <= len(self.source)
                    and self.source[span.start:span.end] == span.text):
                raise EvidenceIntegrityError("Evidence does not match its source span")
        return self
