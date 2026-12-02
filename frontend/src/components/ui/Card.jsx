/** Visual grouping only; choose section/article when the content has that meaning. */
export default function Card({ as: Tag = "div", className = "", children, ...props }) {
  return <Tag {...props} className={`ui-card ${className}`}>{children}</Tag>;
}
