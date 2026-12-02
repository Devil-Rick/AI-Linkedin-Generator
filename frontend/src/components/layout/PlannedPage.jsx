import { Link } from "react-router";
import { ArrowUpRight, Map } from "lucide-react";

export default function PlannedPage({ page }) {
  const Icon = page?.icon || Map;
  return <section className="planned-page" style={{ "--feature-color": `var(--feature-${page?.color || "overview"})` }}>
    <div className="planned-mark" aria-hidden="true"><Icon size={40} strokeWidth={1.5} /><span /><span /><span /></div>
    <h1>{page?.label || "This page isn’t here"}</h1>
    <p className="planned-lead title-2">{page?.description || "Let’s get back to your next idea."}</p>
    <p className="planned-detail body-3">{page?.detail || "The address may have changed. Open AI Studio to keep working on your draft."}</p>
    {page && <span className="planned-status caption-4">Planned · Not available yet</span>}
    <Link to="/studio" className="ui-button ui-button--secondary ui-button--sm button-sm">Open AI Studio<ArrowUpRight size={18} aria-hidden="true" /></Link>
  </section>;
}
