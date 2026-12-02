/** Keep labels, native controls and field-specific error text together. */
export function Field({ id, label, error, children, className = "" }) {
  return <div className={`ui-field ${className}`}>
    <label className="title-4" htmlFor={id}>{label}</label>
    {children}
    {error && <p id={`${id}-error`} className="field-error caption-2">{error}</p>}
  </div>;
}

function Control({ as: Tag, error, className = "", "aria-describedby": describedBy, ...props }) {
  const description = [describedBy, error && props.id && `${props.id}-error`].filter(Boolean).join(" ");
  return <Tag {...props} className={`ui-control body-3 ${className}`}
    aria-invalid={error ? true : undefined} aria-describedby={description || undefined} />;
}

export function Input(props) { return <Control as="input" {...props} />; }
export function Textarea(props) { return <Control as="textarea" {...props} />; }
export function Select(props) { return <Control as="select" {...props} />; }
