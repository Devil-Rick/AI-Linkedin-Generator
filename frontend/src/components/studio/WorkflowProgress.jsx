import Button from "../ui/Button";
import "./workflow-progress.css";

const labels = { pending: "Waiting", running: "Writing", completed: "Ready", failed: "Unavailable" };

export default function WorkflowProgress({ progress, onCancel }) {
  const { preparation, evaluation, writers } = progress;
  const writing = Object.values(writers).some(value => value !== "pending");
  let heading = "Starting generation";
  if (preparation === "running") heading = "Understanding your experience";
  if (progress.retrieval === "running") heading = "Searching for relevant knowledge";
  if (preparation === "running" && progress.retrieval === "completed") heading = "Preparing writer prompts";
  if (preparation === "completed") heading = "Writing instructions ready";
  if (writing) heading = "Generating drafts";
  if (evaluation === "running") heading = "Evaluating available drafts";
  if (evaluation === "completed") heading = "Evaluation complete";
  if (evaluation === "unavailable") heading = "Evaluation unavailable";
  return <section className="workflow-progress" aria-label="Generation progress">
    <div className="workflow-heading"><strong role="status">{heading}</strong>
      <Button size="sm" variant="ghost" onClick={onCancel}>Stop waiting</Button></div>
    {writing && <dl>{Object.entries(writers).map(([id, status]) =>
      <div key={id}><dt>{id === "draft-a" ? "Gemini" : "Groq"}</dt>
        <dd data-state={status}>{labels[status]}</dd></div>)}</dl>}
  </section>;
}
