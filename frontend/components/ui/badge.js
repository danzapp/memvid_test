import { cn } from '../../lib/utils'

export function Badge({ className, variant = 'muted', children }) {
  const variants = {
    muted: 'bg-muted/60 text-muted-foreground',
    outline: 'border border-border text-muted-foreground',
  }

  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium uppercase tracking-wide',
        variants[variant],
        className
      )}
    >
      {children}
    </span>
  )
}
