import { useEffect, useMemo, useRef, useState } from 'react'
import ApiBanner from '../components/ApiBanner'
import Progress from '../components/Progress'
import Spinner from '../components/Spinner'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { Textarea } from '../components/ui/textarea'
import { Badge } from '../components/ui/badge'

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || '/api'
const ACCEPTED_FORMATS = '.txt,.md,.pdf,.rtf,.doc,.docx'
const ACCEPTED_LABEL = ACCEPTED_FORMATS.split(',').map((ext) => ext.trim()).join(', ')
const CODEC_OPTIONS = [
  { value: 'h264', label: 'H.264 (compatibile con browser)' },
  { value: 'h265', label: 'H.265 / HEVC' },
  { value: 'mp4v', label: 'MPEG-4 Visual' },
]

function formatBytes(bytes = 0) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const exp = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  return `${(bytes / Math.pow(1024, exp)).toFixed(exp === 0 ? 0 : 1)} ${units[exp]}`
}

export default function Home() {
  const [datasetId, setDatasetId] = useState('workspace')
  const [datasetInput, setDatasetInput] = useState('workspace')

  const [apiOnline, setApiOnline] = useState(true)
  const [checkingApi, setCheckingApi] = useState(false)

  const [sources, setSources] = useState([])
  const [sourceError, setSourceError] = useState('')
  const [sourcesDirty, setSourcesDirty] = useState(false)
  const [topics, setTopics] = useState([])
  const [draggingIndex, setDraggingIndex] = useState(null)

  const [textDraft, setTextDraft] = useState('')
  const [selectedFiles, setSelectedFiles] = useState([])
  const [uploading, setUploading] = useState(false)
  const [savingText, setSavingText] = useState(false)

  const [processing, setProcessing] = useState(false)
  const [task, setTask] = useState(null)
  const [codec, setCodec] = useState('h264')
  const [codecPickerOpen, setCodecPickerOpen] = useState(false)
  const [pendingCodec, setPendingCodec] = useState('h264')

  const [videoAvailable, setVideoAvailable] = useState(false)
  const [showVideo, setShowVideo] = useState(false)
  const [videoVersion, setVideoVersion] = useState(0)
  const [videoError, setVideoError] = useState('')

  const [messages, setMessages] = useState([])
  const [prompt, setPrompt] = useState('')
  const [chatting, setChatting] = useState(false)
  const [chatError, setChatError] = useState('')
  const fileInputRef = useRef(null)
  const draggingIndexRef = useRef(null)

  useEffect(() => {
    const init = async () => {
      if (!datasetId) return
      await ensureDataset(datasetId)
      await refreshFiles(datasetId, { markPristine: true })
      setTopics([])
    }
    init()
  }, [datasetId])

  useEffect(() => {
    const init = async () => {
      await checkHealth()
    }
    init()
  }, [])

  const checkHealth = async () => {
    try {
      setCheckingApi(true)
      const controller = new AbortController()
      const timeout = setTimeout(() => controller.abort(), 2500)
      const res = await fetch(`${API_BASE}/api/health`, { signal: controller.signal })
      clearTimeout(timeout)
      setApiOnline(res.ok)
    } catch (_) {
      setApiOnline(false)
    } finally {
      setCheckingApi(false)
    }
  }

  const ensureDataset = async (id) => {
    const dataset = id?.trim()
    if (!dataset) return
    await fetch(`${API_BASE}/api/datasets`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dataset_id: dataset }),
    })
  }

  const refreshFiles = async (id = datasetId, options = {}) => {
    const { markPristine = false } = options
    try {
      const res = await fetch(`${API_BASE}/api/datasets/${encodeURIComponent(id)}/files`)
      if (!res.ok) throw new Error('Impossibile ottenere i file')
      const data = await res.json()
      setSources(Array.isArray(data.files) ? data.files : [])
      if (markPristine) {
        setSourcesDirty(false)
      }
    } catch (error) {
      setSourceError(error.message)
    }
  }

  const handleApplyDataset = async () => {
    const normalized = datasetInput.trim()
    if (!normalized) return
    if (normalized === datasetId) return
    setDatasetId(normalized)
    setMessages([])
    setVideoAvailable(false)
    setShowVideo(false)
    setVideoVersion((v) => v + 1)
  }

  const handleUploadInput = (event) => {
    const files = Array.from(event.target.files || [])
    setSelectedFiles(files)
    event.target.value = ''
  }

  const triggerFilePicker = () => {
    fileInputRef.current?.click()
  }

  const uploadFiles = async () => {
    if (selectedFiles.length === 0) return
    setUploading(true)
    setSourceError('')
    try {
      await ensureDataset(datasetId)
      const form = new FormData()
      selectedFiles.forEach((file) => form.append('files', file))
      const res = await fetch(`${API_BASE}/api/upload?dataset_id=${encodeURIComponent(datasetId)}`, {
        method: 'POST',
        body: form,
      })
      if (!res.ok) throw new Error('Upload non riuscito')
      await refreshFiles(datasetId)
      setSourcesDirty(true)
      setTopics([])
      setSelectedFiles([])
      setVideoAvailable(false)
      setShowVideo(false)
    } catch (error) {
      setSourceError(error.message)
    } finally {
      setUploading(false)
    }
  }

  const handleAddText = async () => {
    const content = textDraft.trim()
    if (!content) return
    setSavingText(true)
    setSourceError('')
    try {
      await ensureDataset(datasetId)
      const file = new File([content], `nota-${Date.now()}.txt`, { type: 'text/plain' })
      const form = new FormData()
      form.append('files', file)
      const res = await fetch(`${API_BASE}/api/upload?dataset_id=${encodeURIComponent(datasetId)}`, {
        method: 'POST',
        body: form,
      })
      if (!res.ok) throw new Error('Salvataggio del testo non riuscito')
      await refreshFiles(datasetId)
      setSourcesDirty(true)
      setTopics([])
      setTextDraft('')
      setVideoAvailable(false)
      setShowVideo(false)
    } catch (error) {
      setSourceError(error.message)
    } finally {
      setSavingText(false)
    }
  }

  const handleRemoveFile = async (filename) => {
    try {
      await fetch(
        `${API_BASE}/api/datasets/${encodeURIComponent(datasetId)}/files/${encodeURIComponent(filename)}`,
        { method: 'DELETE' }
      )
      await refreshFiles(datasetId)
      setSourcesDirty(true)
      setTopics([])
      setVideoAvailable(false)
      setShowVideo(false)
    } catch (_) {
      // ignore
    }
  }

  const handleResetSources = async () => {
    await fetch(`${API_BASE}/api/datasets/${encodeURIComponent(datasetId)}/reset`, { method: 'POST' })
    setSources([])
    setVideoAvailable(false)
    setShowVideo(false)
    setVideoVersion((v) => v + 1)
    setSourcesDirty(false)
    setTopics([])
  }

  const persistOrder = async (order) => {
    try {
      await fetch(`${API_BASE}/api/datasets/${encodeURIComponent(datasetId)}/order`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ order }),
      })
    } catch (error) {
      console.error('Impossibile salvare l\'ordine delle fonti', error)
    }
  }

  const reorderSources = (from, to) => {
    if (from === null || to === null || from === to) return
    let nextOrder = null
    setSources((prev) => {
      const next = [...prev]
      const [moved] = next.splice(from, 1)
      next.splice(to, 0, moved)
      nextOrder = next
      return next
    })
    if (nextOrder) {
      persistOrder(nextOrder)
    }
    setSourcesDirty(true)
    setTopics([])
    setVideoAvailable(false)
    setShowVideo(false)
  }

  const handleDragStart = (index) => (event) => {
    if (processing) return
    draggingIndexRef.current = index
    setDraggingIndex(index)
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', sources[index])
  }

  const handleDragOver = (index) => (event) => {
    if (processing) return
    event.preventDefault()
    event.dataTransfer.dropEffect = 'move'
  }

  const handleDrop = (index) => (event) => {
    event.preventDefault()
    if (processing) return
    const from = draggingIndexRef.current
    draggingIndexRef.current = null
    reorderSources(from, index)
    setDraggingIndex(null)
  }

  const handleDragEnd = () => {
    draggingIndexRef.current = null
    setDraggingIndex(null)
  }

  const openCodecPicker = () => {
    setPendingCodec(codec)
    setCodecPickerOpen(true)
  }

  const startBuild = async (selectedCodec) => {
    if (buildDisabled) {
      setCodecPickerOpen(false)
      return
    }
    setCodecPickerOpen(false)
    setProcessing(true)
    setTask(null)
    setVideoError('')
    setSourceError('')
    setVideoAvailable(false)
    setShowVideo(false)
    setTopics([])
    try {
      await ensureDataset(datasetId)
      const res = await fetch(`${API_BASE}/api/build`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dataset_id: datasetId, codec: selectedCodec, ordered_sources: sources }),
      })
      if (!res.ok) throw new Error('Elaborazione non avviata')
      const data = await res.json()
      const taskId = data.task_id
      setCodec(selectedCodec)
      const poll = setInterval(async () => {
        try {
          const response = await fetch(`${API_BASE}/api/tasks/${taskId}`)
          if (!response.ok) return
          const t = await response.json()
          setTask(t)
          if (t.status === 'DONE') {
            clearInterval(poll)
            setProcessing(false)
            setVideoAvailable(true)
            setVideoVersion((v) => v + 1)
            setSourcesDirty(false)
            const builtTopics = Array.isArray(t.result?.stats?.topics) ? t.result.stats.topics : []
            setTopics(builtTopics)
          }
          if (t.status === 'ERROR') {
            clearInterval(poll)
            setProcessing(false)
          }
        } catch (_) {
          clearInterval(poll)
          setProcessing(false)
        }
      }, 900)
    } catch (error) {
      setProcessing(false)
      setSourceError(error.message)
    }
  }

  const toggleVideo = () => {
    const next = !showVideo
    setShowVideo(next)
    if (next) {
      setVideoError('')
      setVideoVersion((v) => v + 1)
    }
  }

  const sendPrompt = async () => {
    const trimmed = prompt.trim()
    if (!trimmed) return
    if (chatDisabled) return
    setPrompt('')
    setChatError('')
    setChatting(true)
    try {
      const userMessage = { role: 'user', content: trimmed }
      setMessages([userMessage])
      const res = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dataset_id: datasetId, message: trimmed, top_k: 5 }),
      })
      if (!res.ok) {
        let detail = `HTTP ${res.status}`
        try {
          const err = await res.json()
          if (err?.detail || err?.error) detail = err.detail || err.error
        } catch (_) {
          // ignore json parse errors
        }
        setChatError(`Risposta non disponibile: ${detail}`)
        setMessages([userMessage])
        return
      }
      const data = await res.json()
      const assistantMessage = {
        role: 'assistant',
        content: data.answer || 'Nessuna risposta disponibile.',
        citations: Array.isArray(data.citations) ? data.citations : [],
      }
      setMessages([userMessage, assistantMessage])
    } catch (error) {
      setChatError(error.message)
    } finally {
      setChatting(false)
    }
  }

  const startNewChat = () => {
    setMessages([])
    setPrompt('')
    setChatError('')
  }

  const fileQueueLabel = useMemo(() => {
    if (selectedFiles.length === 0) return 'Nessun file selezionato.'
    return selectedFiles.map((file) => `${file.name} (${formatBytes(file.size)})`).join(', ')
  }, [selectedFiles])

  const hasSources = sources.length > 0
  const chatDisabled = processing || !hasSources
  const buildDisabled = processing || !hasSources || !sourcesDirty
  const buildHint = !hasSources
    ? 'Carica o incolla almeno una fonte per avviare l\'elaborazione.'
    : !sourcesDirty
    ? 'Le fonti non hanno subito modifiche dalla precedente elaborazione.'
    : ''

  return (
    <div className="min-h-screen bg-gradient-to-b from-background via-background/90 to-background px-4 pb-16 text-foreground">
      <div className="mx-auto flex w-full max-w-5xl flex-col gap-8 pt-12">
        {!apiOnline ? <ApiBanner checking={checkingApi} onRetry={checkHealth} /> : null}

        <section className="section-card">
          <div className="flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
            <div className="space-y-4">
              <Badge className="bg-primary/15 text-primary">MemVid</Badge>
              <div>
                <h1 className="text-3xl font-semibold md:text-4xl">MemVid Studio</h1>
                <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
                  Carica le tue fonti (testo o documenti) ed elabora un memory video pronto per la ricerca e la chat contestuale.
                </p>
              </div>
            </div>
            <div className="w-full max-w-xs space-y-2">
              <span className="muted-label">Dataset</span>
              <div className="flex gap-2">
                <Input value={datasetInput} onChange={(e) => setDatasetInput(e.target.value)} placeholder="workspace" />
                <Button variant="outline" onClick={handleApplyDataset} disabled={!datasetInput.trim() || datasetInput.trim() === datasetId}>
                  Applica
                </Button>
              </div>
            </div>
          </div>
        </section>

        <section className="section-card">
          <div className="flex items-center justify-between gap-4">
            <div>
              <span className="muted-label">01 · Gestione fonti</span>
              <h2 className="text-2xl">Carica, modifica, organizza</h2>
            </div>
            <Button variant="ghost" size="sm" onClick={handleResetSources}>
              Svuota fonti
            </Button>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <div className="space-y-3">
              <p className="text-sm text-muted-foreground">Incolla rapidamente un testo (massimo qualche paragrafo).</p>
              <Textarea
                value={textDraft}
                onChange={(e) => setTextDraft(e.target.value)}
                placeholder="Incolla un contenuto, ad esempio un comunicato o un riassunto."
              />
              <div className="flex justify-end">
                <Button onClick={handleAddText} disabled={!textDraft.trim() || savingText}>
                  {savingText ? 'Salvataggio…' : 'Aggiungi testo'}
                </Button>
              </div>
            </div>

            <div className="space-y-3">
              <p className="text-sm text-muted-foreground">Oppure carica documenti supportati ({ACCEPTED_LABEL}).</p>
              <input
                ref={fileInputRef}
                id="dataset-files"
                type="file"
                accept={ACCEPTED_FORMATS}
                multiple
                onChange={handleUploadInput}
                className="sr-only"
              />
              <Button type="button" variant="outline" onClick={triggerFilePicker}>
                Scegli documenti
              </Button>
              <p className="text-xs text-muted-foreground">{fileQueueLabel}</p>
              <div className="flex justify-end">
                <Button onClick={uploadFiles} disabled={selectedFiles.length === 0 || uploading}>
                  {uploading ? 'Caricamento…' : 'Carica documenti'}
                </Button>
              </div>
            </div>
          </div>

          {sourceError ? <p className="mt-4 text-sm text-destructive">{sourceError}</p> : null}

          <div className="mt-6">
            <span className="muted-label">Fonti presenti</span>
            {sources.length > 0 ? (
              <p className="mt-1 text-xs text-muted-foreground">Trascina le fonti per definire l&apos;ordine di elaborazione.</p>
            ) : null}
            {sources.length === 0 ? (
              <p className="mt-2 text-sm text-muted-foreground">Nessun file disponibile. Aggiungi un testo o carica un documento per iniziare.</p>
            ) : (
              <ul className="mt-3 grid gap-2">
                {sources.map((name, index) => (
                  <li
                    key={name}
                    className={`flex items-center justify-between rounded-lg border px-3 py-2 text-sm transition ${
                      processing
                        ? 'cursor-not-allowed border-border/60 bg-background/50'
                        : draggingIndex === index
                        ? 'cursor-grabbing border-primary bg-background/80 shadow-inner'
                        : 'cursor-grab border-border/80 bg-background/60 hover:border-primary'
                    }`}
                    draggable={!processing}
                    onDragStart={handleDragStart(index)}
                    onDragOver={handleDragOver(index)}
                    onDrop={handleDrop(index)}
                    onDragEnd={handleDragEnd}
                  >
                    <span className="flex min-w-0 items-center gap-2 pr-3">
                      <span className="text-lg leading-none text-muted-foreground">⋮⋮</span>
                      <span className="truncate">{name}</span>
                    </span>
                    <Button variant="ghost" size="sm" onClick={() => handleRemoveFile(name)}>
                      Rimuovi
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        <section className="section-card space-y-6">
          <div className="flex flex-col gap-2">
            <span className="muted-label">02 · Gestione indice</span>
            <h2 className="text-2xl">Elabora fonti e prepara il video</h2>
            <p className="text-sm text-muted-foreground">
              Seleziona le fonti, scegli il codec al momento dell&apos;elaborazione ed esporta un memory video consultabile.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={openCodecPicker} disabled={buildDisabled}>
              Elabora fonti
            </Button>
            {processing ? <Spinner label="Elaborazione in corso" /> : null}
            {task ? <Progress value={task.progress || 0} label={`Stato · ${task.status}`} /> : null}
          </div>

          {buildHint ? <p className="text-xs text-muted-foreground">{buildHint}</p> : null}

          {task?.detail ? <p className="text-sm text-muted-foreground">{task.detail}</p> : null}

          <div className="flex flex-col gap-3">
            <div className="flex items-center gap-3">
              <Button variant="ghost" size="sm" onClick={toggleVideo} disabled={!videoAvailable}>
                {showVideo ? 'Nascondi anteprima video' : 'Mostra anteprima video'}
              </Button>
              <span className="text-xs text-muted-foreground">Codec corrente: {CODEC_OPTIONS.find((c) => c.value === codec)?.label || codec}</span>
            </div>
            {videoError ? <span className="text-sm text-destructive">{videoError}</span> : null}
            {showVideo ? (
              <div className="overflow-hidden rounded-xl border border-border/80 bg-black/60">
                <video crossOrigin="anonymous"
                  key={`${datasetId}-${videoVersion}`}
                  className="aspect-video w-full"
                  muted
                  loop
                  playsInline
                  autoPlay
                  preload="auto"
                  src={`${API_BASE}/api/video/${encodeURIComponent(datasetId)}?v=${videoVersion}`}
                  onLoadedMetadata={e => console.log('🔍 Video metadata:', e.target.videoWidth, e.target.videoHeight)}
                  onCanPlay={e => console.log('🔍 Video canPlay event')}
                  onProgress={e => console.log('🔍 Video progress event')}
                  onError={e => {
                    const code = e.target.error ? e.target.error.code : 'unknown';
                    console.error('❌ Video error code:', code);
                  }}
                  controls
                />
              </div>
            ) : null}
            {topics.length > 0 ? (
              <div className="space-y-2 rounded-xl border border-border/80 bg-background/60 px-4 py-3 text-sm">
                <span className="text-xs uppercase tracking-[0.3em] text-muted-foreground">Topic individuati</span>
                <ul className="space-y-2">
                  {topics.map((topic, index) => (
                    <li key={`${topic.source || 'sorgente'}-${index}`} className="rounded-md bg-muted/40 px-3 py-2">
                      <span className="font-medium text-foreground">{topic.source || 'Sorgente'}</span>
                      <span className="ml-2 text-muted-foreground/80">{topic.summary}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        </section>

        <section className="section-card space-y-6">
          <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
            <div>
              <span className="muted-label">03 · Chat</span>
              <h2 className="text-2xl">Interroga la memoria</h2>
              <p className="text-sm text-muted-foreground">Invia una domanda per ottenere una risposta sintetica con citazioni contestuali.</p>
            </div>
            <Button variant="ghost" size="sm" onClick={startNewChat}>
              Nuova chat
            </Button>
          </div>

          <div className="space-y-4">
            <div className="h-64 overflow-hidden rounded-xl border border-border/80 bg-background/40 p-4">
              {messages.length === 0 ? (
                <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                  Invia una domanda per iniziare.
                </div>
              ) : (
                <div className="flex h-full flex-col gap-4 overflow-y-auto pr-2">
                  {messages.map((message, index) => (
                    <div
                      key={index}
                      className={
                        message.role === 'user'
                          ? 'ml-auto max-w-[80%] rounded-2xl bg-primary/90 px-4 py-3 text-sm text-primary-foreground shadow'
                          : 'mr-auto max-w-[80%] space-y-2 rounded-2xl bg-card px-4 py-3 text-sm text-foreground shadow'
                      }
                    >
                      <p className="whitespace-pre-line leading-relaxed">{message.content}</p>
                      {message.role === 'assistant' && message.citations?.length ? (
                        <div className="space-y-2">
                          <span className="text-xs uppercase tracking-[0.3em] text-muted-foreground">Fonti</span>
                          <ul className="space-y-1 text-xs text-muted-foreground">
                            {message.citations.map((cite, i) => (
                              <li key={`${cite.chunk_id}-${i}`} className="rounded-md bg-muted/40 px-3 py-2">
                                <span className="font-medium text-foreground">{cite.label}</span>
                                {cite.source ? <span className="ml-2 font-medium text-foreground/80">{cite.source}</span> : null}
                                <span className="ml-2 text-muted-foreground/80">{cite.text}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="space-y-3">
              <Textarea
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder="Chiedi qualcosa sulle tue fonti elaborate…"
                disabled={chatDisabled || chatting}
              />
              <div className="flex flex-wrap items-center gap-3">
                <Button onClick={sendPrompt} disabled={chatDisabled || chatting || !prompt.trim()}>
                  {chatting ? 'Invio…' : 'Invia'}
                </Button>
                {chatting ? <Spinner label="Sto elaborando la risposta" /> : null}
                {chatError ? <span className="text-sm text-destructive">{chatError}</span> : null}
                {chatDisabled ? (
                  <span className="text-sm text-muted-foreground">
                    {processing ? 'Attendi il completamento dell\'elaborazione delle fonti.' : 'Carica e elabora almeno una fonte per avviare la conversazione.'}
                  </span>
                ) : null}
              </div>
            </div>
          </div>
        </section>
      </div>

      {codecPickerOpen ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-md space-y-4 rounded-2xl border border-border bg-card p-6 shadow-lg">
            <div>
              <h3 className="text-xl font-semibold">Scegli il codec</h3>
              <p className="mt-1 text-sm text-muted-foreground">
                Il codec determina compatibilità e dimensione del video. Se non sei sicuro scegli H.264.
              </p>
            </div>
            <div className="space-y-2">
              <label className="text-sm text-muted-foreground" htmlFor="codec-picker">
                Codec video
              </label>
              <select
                id="codec-picker"
                value={pendingCodec}
                onChange={(e) => setPendingCodec(e.target.value)}
                className="h-11 w-full rounded-md border border-input bg-background px-3 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {CODEC_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setCodecPickerOpen(false)}>
                Annulla
              </Button>
              <Button onClick={() => startBuild(pendingCodec)}>Avvia elaborazione</Button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  )
}
