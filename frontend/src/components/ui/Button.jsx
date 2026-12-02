// Complete class names stay visible to Tailwind's source scanner.
const variants = {
  primary: "ui-button--primary",
  secondary: "ui-button--secondary",
  ghost: "ui-button--ghost",
};
const sizes = { md: "ui-button--md", sm: "ui-button--sm", icon: "ui-button--icon" };

/** Native button semantics; callers opt into form submission explicitly. */
export default function Button({ variant = "secondary", size = "md", className = "", children, ...props }) {
  return <button type="button" {...props}
    className={`ui-button ${variants[variant] || variants.secondary} ${sizes[size] || sizes.md} ${className}`}>
    {children}
  </button>;
}
