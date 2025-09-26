export default function Spinner({ label }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-muted-foreground" role="status" aria-live="polite">
      <span className="loader" />
      {label ? <span>{label}</span> : null}
    </span>
  )
}
