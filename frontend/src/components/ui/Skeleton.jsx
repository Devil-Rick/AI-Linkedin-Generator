/** One accessible status message; decorative lines stay outside the accessibility tree. */
export default function Skeleton({ label, className = "" }) {
  return <div className={`ui-skeleton ${className}`} role="status">
    <span className="sr-only">{label}</span>
    <div aria-hidden="true" className="skeleton-lines">
      <span /><span /><span />
    </div>
  </div>;
}
