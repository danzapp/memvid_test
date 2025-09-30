import { useState } from 'react'
import { Button } from './ui/button'

const HelpButton = ({ onStartTour }) => {
  const [isOpen, setIsOpen] = useState(false)

  return (
    <div className="relative">
      <Button
        variant="ghost"
        size="sm"
        onClick={() => setIsOpen(!isOpen)}
        className="h-8 w-8 rounded-full p-0 text-muted-foreground hover:text-foreground"
        title="Aiuto"
      >
        <svg
          xmlns="http://www.w3.org/2000/svg"
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <circle cx="12" cy="12" r="10"/>
          <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/>
          <path d="M12 17h.01"/>
        </svg>
      </Button>

      {isOpen && (
        <>
          <div
            className="fixed inset-0 z-10"
            onClick={() => setIsOpen(false)}
          />
          <div className="absolute right-0 top-full z-20 mt-2 w-64 rounded-lg border border-border bg-card p-4 shadow-lg">
            <div className="space-y-3">
              <div>
                <h4 className="font-semibold text-sm">MemVid Studio</h4>
                <p className="text-xs text-muted-foreground mt-1">
                  Sistema per elaborare documenti in memory video ricercabili
                </p>
              </div>
              
              <div className="space-y-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    onStartTour()
                    setIsOpen(false)
                  }}
                  className="w-full justify-start text-xs"
                >
                  <span className="mr-2">🎯</span>
                  Avvia tour guidato
                </Button>
                
                <div className="text-xs text-muted-foreground space-y-1">
                  <div className="flex items-center gap-2">
                    <span>📁</span>
                    <span>Carica fonti (testo/documenti)</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span>⚙️</span>
                    <span>Elabora in memory video</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span>💬</span>
                    <span>Interroga con citazioni</span>
                  </div>
                </div>
              </div>

              <div className="border-t pt-2">
                <p className="text-xs text-muted-foreground">
                  Per maggiori dettagli consulta la{' '}
                  <a
                    href="https://github.com/memvid/memvid"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary hover:underline"
                  >
                    documentazione ufficiale
                  </a>
                </p>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

export default HelpButton