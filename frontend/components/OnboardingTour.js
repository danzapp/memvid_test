import { useState, useEffect } from 'react'
import Joyride, { ACTIONS, EVENTS, STATUS } from 'react-joyride'

const OnboardingTour = ({ 
  isActive = false, 
  onComplete = () => {}, 
  sources = [], 
  processing = false, 
  videoAvailable = false,
  topics = [],
  hasMessages = false 
}) => {
  const [run, setRun] = useState(false)
  const [stepIndex, setStepIndex] = useState(0)
  const [isMounted, setIsMounted] = useState(false)

  useEffect(() => {
    setIsMounted(true)
  }, [])

  useEffect(() => {
    if (isActive && isMounted) {
      setRun(true)
      setStepIndex(0)
    } else {
      setRun(false)
    }
  }, [isActive, isMounted])

  const getSteps = () => {
    const baseSteps = [
      {
        target: '.tour-dataset',
        title: '🎯 Dashboard e Dataset',
        content: (
          <div className="space-y-3">
            <p>
              Benvenuto in <strong>MemVid Studio</strong>! Questa è la tua dashboard principale.
            </p>
            <p>
              Inizia impostando il <strong>Dataset ID</strong> - questo identifica il tuo spazio di lavoro. 
              Tutte le operazioni (fonti, elaborazione, chat) useranno questo contesto.
            </p>
            <div className="text-sm text-blue-600 bg-blue-50 p-2 rounded">
              💡 <strong>Suggerimento:</strong> Usa "workspace" per iniziare, oppure crea un ID personalizzato per il tuo progetto.
            </div>
          </div>
        ),
        placement: 'bottom',
        disableBeacon: true,
      },
      {
        target: '.tour-upload',
        title: '📁 Gestione delle Fonti', 
        content: (
          <div className="space-y-3">
            <p>
              Qui gestisci le tue <strong>fonti di contenuto</strong>. Hai due modalità:
            </p>
            <ul className="space-y-1 text-sm">
              <li>• <strong>Testo rapido:</strong> Incolla direttamente contenuti brevi</li>
              <li>• <strong>Documenti:</strong> Carica file PDF, Word, Markdown, txt</li>
            </ul>
            <div className="text-sm text-green-600 bg-green-50 p-2 rounded">
              ✨ <strong>Pro tip:</strong> Trascina i file nell'elenco per definire l'ordine di elaborazione!
            </div>
          </div>
        ),
        placement: 'top'
      },
      {
        target: '.tour-text-input',
        title: '✍️ Input Testo Rapido',
        content: (
          <div className="space-y-2">
            <p>
              Usa questa area per aggiungere velocemente <strong>note, riassunti o comunicati</strong>.
            </p>
            <p className="text-sm text-gray-600">
              Perfetto per contenuti fino a qualche paragrafo - viene automaticamente salvato come file.
            </p>
          </div>
        ),
        placement: 'right'
      },
      {
        target: '.tour-file-input', 
        title: '📄 Caricamento Documenti',
        content: (
          <div className="space-y-2">
            <p>
              Carica i tuoi <strong>documenti principali</strong> qui.
            </p>
            <p className="text-sm">
              Formati supportati: <span className="font-mono text-blue-600">PDF, DOC, DOCX, MD, TXT, RTF</span>
            </p>
            <p className="text-sm text-gray-600">
              I documenti più grandi vengono processati automaticamente in chunk ottimizzati.
            </p>
          </div>
        ),
        placement: 'left'
      }
    ]

    // Step condizionali basati sullo stato
    if (sources.length > 0) {
      baseSteps.push({
        target: '.tour-sources-list',
        title: '📋 Elenco Fonti Caricate',
        content: (
          <div className="space-y-2">
            <p>
              Eccellente! Hai caricato <strong>{sources.length} fonte{sources.length > 1 ? 'i' : ''}</strong>.
            </p>
            <p className="text-sm">
              Puoi <strong>trascinare</strong> gli elementi per riordinarli secondo le tue priorità.
            </p>
            <p className="text-sm text-amber-600">
              ⚡ L'ordine influenza come MemVid elabora e indicizza i contenuti.
            </p>
          </div>
        ),
        placement: 'top'
      })
    }

    baseSteps.push({
      target: '.tour-build',
      title: '⚙️ Elaborazione e Memory Video',
      content: (
        <div className="space-y-3">
          <p>
            Qui avvii la <strong>creazione del memory video</strong> e dell'indice di ricerca.
          </p>
          <p className="text-sm">
            Il processo include:
          </p>
          <ul className="text-sm space-y-1">
            <li>• Chunking intelligente del contenuto</li>
            <li>• Generazione embeddings per la ricerca</li>
            <li>• Encoding video con codec selezionabile</li>
            <li>• Estrazione automatica dei topic</li>
          </ul>
          <div className="text-sm text-purple-600 bg-purple-50 p-2 rounded">
            🎬 Il video risultante sarà consultabile frame per frame!
          </div>
        </div>
      ),
      placement: 'bottom'
    })

    if (processing) {
      baseSteps.push({
        target: '.tour-process-btn',
        title: '⏳ Elaborazione in Corso',
        content: (
          <div className="space-y-2">
            <p>
              Great! L'elaborazione è <strong>attiva</strong>.
            </p>
            <p className="text-sm text-gray-600">
              Puoi seguire i progressi nella barra di stato. Il processo può richiedere alcuni minuti a seconda della dimensione delle fonti.
            </p>
          </div>
        ),
        placement: 'bottom'
      })
    }

    if (videoAvailable) {
      baseSteps.push({
        target: '.tour-video-section',
        title: '🎥 Memory Video Pronto',
        content: (
          <div className="space-y-2">
            <p>
              Perfetto! Il tuo <strong>memory video è pronto</strong>.
            </p>
            <p className="text-sm">
              Clicca su "Mostra anteprima video" per vedere il risultato. Ogni frame corrisponde a un chunk del contenuto elaborato.
            </p>
          </div>
        ),
        placement: 'top'
      })
    }

    if (topics.length > 0) {
      baseSteps.push({
        target: '.tour-topics',
        title: '🏷️ Topic Estratti',
        content: (
          <div className="space-y-2">
            <p>
              MemVid ha identificato <strong>{topics.length} topic principali</strong> dalle tue fonti.
            </p>
            <p className="text-sm text-gray-600">
              Questi topic aiutano a orientarsi nel contenuto e guidano le ricerche contestuali.
            </p>
          </div>
        ),
        placement: 'top'
      })
    }

    baseSteps.push({
      target: '.tour-chat',
      title: '💬 Chat con la Memoria',
      content: (
        <div className="space-y-3">
          <p>
            L'ultima fase: <strong>interroga la tua memoria</strong>!
          </p>
          <p className="text-sm">
            Fai domande specifiche e ricevi risposte precise con <strong>citazioni puntuali</strong> alle fonti originali.
          </p>
          <div className="text-sm text-indigo-600 bg-indigo-50 p-2 rounded">
            🧠 <strong>MemVid Retriever</strong> trova i chunk più rilevanti e costruisce risposte contestualizzate.
          </div>
          {!videoAvailable && (
            <p className="text-sm text-yellow-600">
              ⚠️ Ricorda di elaborare prima le fonti per attivare la chat.
            </p>
          )}
        </div>
      ),
      placement: 'top'
    })

    if (hasMessages) {
      baseSteps.push({
        target: '.tour-chat-messages',
        title: '📖 Conversazione Attiva',
        content: (
          <div className="space-y-2">
            <p>
              Ottimo! Hai già una <strong>conversazione attiva</strong>.
            </p>
            <p className="text-sm text-gray-600">
              Nota come ogni risposta include le citazioni precise con i riferimenti alle fonti originali.
            </p>
          </div>
        ),
        placement: 'top'
      })
    }

    baseSteps.push({
      target: 'body',
      title: '🎉 Tour Completato!',
      content: (
        <div className="space-y-4">
          <p>
            Congratulazioni! Ora conosci tutte le <strong>funzionalità di MemVid Studio</strong>.
          </p>
          
          <div className="space-y-3">
            <div>
              <h4 className="font-semibold text-sm">🚀 Prossimi passi:</h4>
              <ul className="text-sm space-y-1 mt-1">
                <li>1. Carica le tue fonti (testi o documenti)</li>
                <li>2. Elabora per creare il memory video</li>
                <li>3. Inizia a fare domande nella chat</li>
              </ul>
            </div>
            
            <div className="text-xs text-gray-500 border-t pt-2">
              <p>💡 Puoi riavviare questo tour in qualsiasi momento dal menu di aiuto.</p>
            </div>
          </div>
        </div>
      ),
      placement: 'center'
    })

    return baseSteps
  }

  const handleJoyrideCallback = (data) => {
    const { action, index, status, type } = data

    if ([EVENTS.STEP_AFTER, EVENTS.TARGET_NOT_FOUND].includes(type)) {
      setStepIndex(index + (action === ACTIONS.PREV ? -1 : 1))
    } else if ([STATUS.FINISHED, STATUS.SKIPPED].includes(status)) {
      setRun(false)
      onComplete()
    }
  }

  const joyrideStyles = {
    options: {
      zIndex: 10000,
      primaryColor: '#2563eb',
      arrowColor: '#fff',
      backgroundColor: '#fff',
      overlayColor: 'rgba(0, 0, 0, 0.4)',
      spotlightShadow: '0 0 15px rgba(0, 0, 0, 0.5)',
      textColor: '#333',
      width: 400,
    },
    tooltip: {
      borderRadius: 12,
      fontSize: 14,
      lineHeight: 1.4,
      padding: 20,
    },
    tooltipContainer: {
      textAlign: 'left'
    },
    tooltipTitle: {
      fontSize: 16,
      fontWeight: 600,
      marginBottom: 8,
    },
    tooltipContent: {
      fontSize: 14,
      lineHeight: 1.4
    },
    buttonNext: {
      backgroundColor: '#2563eb',
      borderRadius: 6,
      fontSize: 14,
      fontWeight: 500,
      padding: '8px 16px'
    },
    buttonBack: {
      color: '#6b7280',
      fontSize: 14,
      marginRight: 'auto'
    },
    buttonSkip: {
      color: '#6b7280',
      fontSize: 14
    },
    beacon: {
      innerHeight: 20,
      innerWidth: 20,
      border: '4px solid #2563eb',
      backgroundColor: '#2563eb'
    }
  }

  // Previene errori di hydration renderizzando solo lato client
  if (!isMounted) {
    return null
  }

  return (
    <Joyride
      run={run}
      steps={getSteps()}
      stepIndex={stepIndex}
      continuous
      showSkipButton
      showProgress
      scrollToFirstStep
      disableOverlayClose
      spotlightClicks
      callback={handleJoyrideCallback}
      styles={joyrideStyles}
      locale={{
        skip: 'Salta tour',
        back: 'Indietro', 
        close: 'Chiudi',
        last: 'Termina tour',
        next: 'Avanti',
        open: 'Apri dialogo',
      }}
    />
  )
}

export default OnboardingTour