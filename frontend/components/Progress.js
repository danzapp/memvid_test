export default function Progress({ value = 0, label, detail }) {
  const v = Math.max(0, Math.min(100, value))
  return (
    <div className="flex w-full max-w-sm flex-col gap-1">
      <div className="flex items-center justify-between">
        {label ? <span className="text-xs uppercase tracking-[0.2em] text-muted-foreground">{label}</span> : <span></span>}
        <div className="flex items-center gap-2">
          {detail ? <span className="text-xs text-muted-foreground">{detail}</span> : null}
          <span className="text-[11px] text-muted-foreground">{v.toFixed(0)}%</span>
        </div>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-muted/40">
        <div
          className="h-full rounded-full bg-primary transition-all"
          style={{ width: `${v}%` }}
        />
      </div>
    </div>
  )
}
