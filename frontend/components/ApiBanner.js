import { Button } from './ui/button'

export default function ApiBanner({ checking = false, onRetry }) {
  return (
    <div className="rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <p className="font-medium">Backend non raggiungibile.</p>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={onRetry} disabled={checking}>
            {checking ? 'Verifico…' : 'Riprova'}
          </Button>
          <span className="text-xs text-destructive/80">
            Controlla l&apos;endpoint definito in <code>NEXT_PUBLIC_API_BASE</code>.
          </span>
        </div>
      </div>
    </div>
  )
}
