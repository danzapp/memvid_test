## Demo semplice di Memvid

Questo repository contiene una piccola demo per la libreria Memvid, che codifica testi in un file video MP4 e permette ricerca semantica/QA locale.

### Prerequisiti
- Python 3.9+ consigliato
- macOS/Linux/Windows

Nota: Memvid usa OpenCV; l'installazione via `pip install memvid` provvede alle dipendenze necessarie nella maggior parte degli ambienti.

### Setup (ambiente virtuale consigliato)
```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -U pip
pip install -r requirements.txt
```

In alternativa, per usare la copia clonata del repository ufficiale già presente in `memvid/`:
```bash
pip install -e memvid
```

### Esecuzione della demo
```bash
python demo_memvid.py
```

Cosa fa la demo:
- Crea (se mancante) una memoria video d'esempio: `output/space.mp4` + `output/space_index.json` con 3 frasi.
- Esegue una ricerca semantica su "Apollo 11" e stampa i risultati più rilevanti.
- Avvia una semplice chat (senza LLM, se non configurato) che risponde usando solo il contesto recuperato dalla memoria.

Durante le operazioni più lente (primo download del modello di embedding, encoding video, indicizzazione, ricerca e risposta) viene mostrato un piccolo spinner/loader in console per indicare l'attività in corso.

### Chat interattiva
Per avviare una chat interattiva dopo il setup di base:
```bash
python demo_memvid.py --interactive
```

Opzioni utili:
- `--provider {google,openai,anthropic}` — seleziona il provider LLM
- `--model <nome_modello>` — imposta un modello specifico
- `--api-key <chiave>` — specifica la chiave API; se omessa, si tenta `GOOGLE_API_KEY`/`OPENAI_API_KEY`/`ANTHROPIC_API_KEY` in base al provider
- `--rebuild` — ricostruisce sempre la memoria di esempio

Esempi:
```bash
# Chat interattiva con provider Google (usa GOOGLE_API_KEY se presente)
python demo_memvid.py --interactive --provider google

# Chat interattiva con OpenAI e chiave esplicita
python demo_memvid.py --interactive --provider openai --api-key sk-... 
```

Avvio automatico: se è installato un provider LLM (ad esempio Google) ed è configurata la relativa chiave API in `.env` o nell'ambiente, lo script avvierà automaticamente la chat interattiva anche senza `--interactive` al termine della demo base.

Se vuoi risposte generate da un LLM, imposta una chiave API supportata (es. Google, OpenAI, Anthropic) secondo la documentazione Memvid e crea l'istanza `MemvidChat` con i parametri opportuni. Senza chiave, la chat fornisce comunque risposte basate esclusivamente sul contesto recuperato.

### Pulizia
Per rigenerare da zero la memoria, elimina i file nella cartella `output/` e riesegui la demo.

---

## Web App minimale (FastAPI + Next.js)

Questa versione include uno scaffolding distribuibile con:
- Backend `FastAPI` (upload TXT/PDF, build memoria, stato task, ricerca, chat, video MP4)
- Frontend `Next.js` (UI semplice per selezionare dataset, caricare file, avviare build, cercare e chattare; anteprima video)
- Deploy via `docker-compose`

### Struttura
- `backend/` – API FastAPI e integrazione Memvid
  - `app/main.py` – endpoints REST
  - `app/memvid_service.py` – gestione dataset e chiamate Memvid
  - `app/tasks.py` – task runner in‑memoria per progress
  - `requirements.txt` – dipendenze Python
- `frontend/` – UI Next.js
  - `pages/index.js` – pagina unica con upload/build/search/chat/video
  - `package.json`, `next.config.js`
- `docker-compose.yml` – orchestration per backend e frontend

## Approccio Raccomandato: Docker Compose

**IMPORTANTE**: L'applicazione è progettata per funzionare con Docker Compose. Questo è l'approccio principale e raccomandato.

### Prerequisiti per Testing/Debug

Se devi eseguire test o script Python locali:

```bash
# Attiva sempre il virtual environment
source .venv/bin/activate

# Installa dipendenze se necessario
pip install requests

# Ora puoi eseguire script di test
python test_memvid_pipeline.py
```

**NOTA**: Ricordati sempre di attivare il `.venv` prima di eseguire script Python locali.

### Avvio con Docker (Raccomandato)
```bash
docker-compose up --build
```

**Servizi disponibili:**
- **Frontend**: http://localhost:4000 (Next.js)
- **Backend API**: http://localhost:9000 (FastAPI)

### Risoluzione Problemi Docker

Se la chat restituisce "Si è verificato un errore interno":

1. **Verifica che i container siano attivi:**
   ```bash
   docker ps
   ```

2. **Se hai modificato il codice, rebuilda i container:**
   ```bash
   docker-compose down
   docker-compose up --build
   ```

3. **Controlla i log per errori specifici:**
   ```bash
   docker logs memvid-backend-1
   docker logs memvid-frontend-1
   ```

### Avvio locale (Solo per sviluppo)
**Nota**: Questo approccio è solo per sviluppo. Per produzione usa Docker.

Backend (porta 9000):
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
uvicorn server.main:app --host 0.0.0.0 --port 9000
```

Frontend (porta 4000):
```bash
cd frontend
npm install
npm run dev
```

### Flusso nella UI
1) Inserisci un `Dataset ID`
2) Clicca “Usa dataset d’esempio” oppure carica file `.txt`/`.pdf`
3) Clicca “Build” e attendi la fine (barra/stato)
4) Fai “Ricerca” o prova la “Chat”
5) Guarda l’MP4 generato (player incorporato)

Durante la build vedrai un overlay con barra di avanzamento e descrizione della fase (es. “Preparazione sorgenti”, “Encoding video & indicizzazione”, “Salvataggio metadati”).

### Deploy dietro Nginx (dominio DuckDNS)
- Obiettivo: servire la UI e fare reverse-proxy di `/api` verso FastAPI, così il browser chiama lo stesso dominio (niente CORS).
- Esempio Nginx minimale (HTTPS omesso per brevità):
```
server {
  listen 80;
  server_name tuaapp.duckdns.org;

  # UI Next.js
  location / {
    proxy_pass http://127.0.0.1:4000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
  }

  # API FastAPI
  location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
  }
}
```

- Backend (CORS): esporta l’origine consentita prima di avviare:
  - `FRONTEND_ORIGIN=https://tuaapp.duckdns.org`
- Frontend: usa chiamate relative. Di default ora il codice usa `NEXT_PUBLIC_API_BASE=/api` se la variabile non è impostata, quindi con Nginx funziona out‑of‑the‑box. Per lo sviluppo locale, lo script imposta automaticamente `NEXT_PUBLIC_API_BASE=http://localhost:9000`.

### Script di restart rapido
Per fermare eventuali processi che occupano le porte e riavviare tutto:
```bash
bash scripts/restart.sh            # auto (usa docker solo se il daemon è già attivo, altrimenti local)
bash scripts/restart.sh --docker   # forza docker (down + up --build -d per tutti i servizi)
bash scripts/restart.sh --docker-only --services backend   # riavvia solo il container backend (senza tentare di avviare Docker Desktop)
bash scripts/restart.sh --local    # forza local (uvicorn + next dev, in background)
bash scripts/restart.sh --stop     # solo stop dei processi su 9000/4000
bash scripts/restart.sh --ports 9000 4000  # override porte
```
Log di avvio in `logs/backend.log` e `logs/frontend.log` (modalità locale).

Nota: in modalità `--docker`, lo script prova ad avviare automaticamente Docker Desktop su macOS (o Colima se presente) e attende che il daemon sia disponibile. Su Linux, se il daemon non è attivo, mostra un messaggio con il comando da usare (es. `sudo systemctl start docker`).

### Chiavi LLM
- Imposta nel `.env` (o variabili di ambiente) una delle seguenti chiavi:
  - `GOOGLE_API_KEY` (consigliato per default)
  - `OPENAI_API_KEY`
  - `ANTHROPIC_API_KEY`
- Se non configurate, la chat funziona con fallback “solo contesto”.

### Note tecniche
- Il codec predefinito è `mp4v` (OpenCV) per evitare dipendenze FFmpeg. Puoi estendere il backend per supportare `h264/h265` se necessario.
- Upload PDF supportato: il backend usa `MemvidEncoder.add_pdf(...)` (richiede `PyPDF2`).
- Il video MP4 generato è servito da `GET /api/video/{dataset_id}` e riprodotto nella UI.

### Pulizia/Organizzazione
- I file della vecchia demo (`demo_memvid.py`, `requirements.txt` root) restano per uso locale, ma la soluzione consigliata per distribuzione è tramite `backend/` + `frontend/` + `docker-compose.yml`.
- I dataset costruiti sono salvati in `backend/data/{dataset_id}/` con:
  - `sources/` – file caricati
  - `memory.mp4` – video Memvid
  - `index.json` – indice per retrieval
  - `meta.json` – metadati basilari
- Nota sui dataset: il contenuto è cumulativo per ogni `dataset_id` (i file nella cartella `sources/` vengono riusati). Se vuoi ripartire pulito:
  - Usa un nuovo `dataset_id`, oppure
  - Clicca “Reset dataset” (rimuove file sorgenti e artefatti di build), poi ricarica i file o il sample.

## Risoluzione Problemi

### Configurazione API Keys

Assicurati di avere un file `.env` nella root del progetto:
```bash
GOOGLE_API_KEY=your_google_api_key_here
GRPC_VERBOSITY=ERROR
GRPC_PYTHON_LOG_LEVEL=ERROR
```

### Gestione Errori Chat

**Messaggio**: "Si è verificato un errore interno. Per favore riprova più tardi."
- **Causa**: Problema con l'API LLM o configurazione
- **Soluzione**: Verifica che `GOOGLE_API_KEY` sia valida nel file `.env` e rebuilda i container

**Messaggio**: "Non ho trovato informazioni specifiche su questo argomento nelle fonti disponibili."
- **Causa**: Normale - il sistema non ha trovato contenuto rilevante
- **Soluzione**: Carica più documenti o fai domande più specifiche sui contenuti caricati

### Problemi Docker

**Frontend non risponde su porta 4000:**
```bash
docker-compose down
docker-compose up --build
```

**Backend non risponde su porta 9000:**
```bash
docker logs memvid-backend-1
# Controlla i log per errori specifici
```

**Port mapping Docker:**
- `4000:4000` - Frontend (host:container)
- `9000:9000` - Backend (host:container)