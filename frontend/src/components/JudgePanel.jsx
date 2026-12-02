import { Check, Scale } from "lucide-react";
import Button from "./ui/Button";
import Card from "./ui/Card";
import EmptyState from "./ui/EmptyState";
import Skeleton from "./ui/Skeleton";

const labels = {
  grounding: "Source fidelity",
  audience_fit: "Audience & style",
  hook: "Opening hook",
  readability: "Readability",
  actionability: "Useful takeaway",
};

export default function JudgePanel({ comparison, currentReview, selectedId, post, sourceKey, busy, onSelect, onReview }) {
  const selected = comparison?.candidates.find(candidate => candidate.id === selectedId);
  const reviewResult = currentReview || comparison;
  const candidate = currentReview ? currentReview.candidates[0] : selected;
  const stale = Boolean(reviewResult && (reviewResult.sourceKey !== sourceKey || candidate?.post !== post));
  const review = candidate?.review;
  const hasReview = reviewResult?.judge_status === "reviewed" && review;
  const comparisonWarnings = (comparison?.warnings || []).map(warning =>
    currentReview && warning.startsWith("Judge review")
      ? "The original comparison is unranked. Re-review covers only the current draft."
      : warning);
  return <section id="judge-review" className="judge-panel" aria-labelledby="judge-title">
    <div className="judge-heading">
      <h2 id="judge-title"><Scale size={20} aria-hidden="true" /> Judge feedback</h2>
      <Button size="sm" disabled={busy || !post.trim()} onClick={onReview}>Review current draft</Button>
    </div>
    {!comparison && !currentReview && (busy
      ? <Skeleton label="Preparing editorial feedback" />
      : <EmptyState title="A second perspective on your writing">Gemini and Groq write a draft each. A Gemini judge compares source fidelity, audience fit, hook, readability, and usefulness, then recommends a draft.</EmptyState>)}
    {comparison && <div className="candidate-grid" aria-label="Model drafts">
      {comparison.candidates.map(item => <Card className="candidate-card" key={item.id}>
        <div className="candidate-heading"><strong>{item.provider === "gemini" ? "Gemini" : "Groq"}</strong><span>{item.overall_score == null ? "Unranked" : item.overall_score.toFixed(2) + " / 10"}</span></div>
        <p className="candidate-model">{item.model}</p>
        {comparison.recommended_candidate_id === item.id && <span className="recommendation"><Check size={13} />{comparison.candidates.length > 1 ? "Judge's pick" : "Only available draft"}</span>}
        <details><summary>Read original draft</summary><p className="candidate-copy">{item.post}</p>{item.review && <p>{item.review.rationale}</p>}</details>
        <Button size="sm" disabled={busy || (item.id === selectedId && post === item.post)} onClick={() => onSelect(item)}>Use this draft</Button>
      </Card>)}
    </div>}
    {comparison?.sourceKey !== undefined && comparison.sourceKey !== sourceKey && <p className="judge-warning">Your source, style, or audience changed. Generate again to compare drafts for the new brief.</p>}
    {[...new Set([...comparisonWarnings, ...(currentReview?.warnings || [])])].map(warning => <p className="judge-warning" key={warning}>{warning}</p>)}
    {stale && <p className="judge-warning" role="status">Draft or brief changed. Previous scores and suggestions do not apply to your current text. Review it again before sharing.</p>}
    {hasReview && !stale && <div className="review-details">
      <div className="review-summary"><strong>Editorial score: {candidate.overall_score.toFixed(2)} / 10</strong><span>Judge: {reviewResult.judge_model}</span></div>
      <p>{review.rationale}</p>
      <dl className="score-grid">{Object.entries(labels).map(([key,label]) => <div key={key}><dt>{label}</dt><dd>{review.scores[key]}<small> / 10</small></dd></div>)}</dl>
      <h3>Improve before posting</h3>
      <ul>{review.improvements.map((item,index) => <li key={index}>{item}</li>)}</ul>
      {review.concerns.length > 0 && <><h3>Claims to check</h3><ul>{review.concerns.map((item,index) => <li key={index}>{item}</li>)}</ul></>}
    </div>}
    <p className="help">Scores are the judge's assessment, not verified facts or an engagement prediction. Source fidelity has double weight. Review the final text yourself.</p>
  </section>;
}
