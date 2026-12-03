import { Link } from "react-router";
import { ArrowUpRight } from "lucide-react";
import GeometricIllustration from "../overview/GeometricIllustration";

export default function PlannedPage({ page }) {
  return <section className="planned-page"><div className="planned-copy">
    <h1>{page?.label || "This page isn’t here"}</h1>
    <p className="planned-lead title-2">{page?.description || "Let’s get back to your next idea."}</p>
    <p className="planned-detail body-3">{page?.detail || "The address may have changed. Open AI Studio to keep working on your draft."}</p>
    {page && <span className="planned-status caption-4">Planned · Not available yet</span>}
    <div className="planned-actions"><Link to="/studio" className="ui-button ui-button--secondary ui-button--sm button-sm">Open AI Studio<ArrowUpRight size={18} aria-hidden="true" /></Link><Link to="/">Back to Overview</Link></div>
    </div><div className="planned-sculpture" aria-hidden="true"><GeometricIllustration kind={page?.path.slice(1) || "studio"} /></div>
  </section>;
}
