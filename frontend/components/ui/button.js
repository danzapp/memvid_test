import { forwardRef } from 'react'
import { cn } from '../../lib/utils'

const variants = {
  default:
    'bg-primary text-primary-foreground hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed',
  outline:
    'border border-border bg-transparent text-foreground hover:bg-border/40 disabled:opacity-50 disabled:cursor-not-allowed',
  ghost:
    'text-foreground/80 hover:bg-border/40 disabled:opacity-50 disabled:cursor-not-allowed',
  destructive:
    'bg-destructive text-destructive-foreground hover:bg-destructive/90 disabled:opacity-50 disabled:cursor-not-allowed',
}

const sizes = {
  sm: 'h-9 px-3 text-sm',
  md: 'h-10 px-4 text-sm',
  lg: 'h-11 px-6 text-base',
  icon: 'h-10 w-10',
}

export const Button = forwardRef(function Button(
  { className, variant = 'default', size = 'md', children, ...props },
  ref
) {
  return (
    <button
      ref={ref}
      className={cn(
        'inline-flex items-center justify-center rounded-md font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  )
})
