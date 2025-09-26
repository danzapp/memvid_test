export default function Progress({ value = 0, label }) {
  const v = Math.max(0, Math.min(100, value))
  return (
    <div className="flex w-full max-w-sm flex-col gap-1">
      {label ? <span className="text-xs uppercase tracking-[0.2em] text-muted-foreground">{label}</span> : null}
      <div className="h-2 w-full overflow-hidden rounded-full bg-muted/40">
        <div
          className="h-full rounded-full bg-primary transition-all"
          style={{ width: `${v}%` }}
        />
      </div>
      <span className="text-[11px] text-muted-foreground">{v.toFixed(0)}%</span>
    </div>
  )
}
