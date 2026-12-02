export default function EmptyState({ title, children, className = "" }) {
  return <div className={`ui-empty ${className}`}>
    <p className="title-3">{title}</p>
    <p className="body-6">{children}</p>
  </div>;
}
