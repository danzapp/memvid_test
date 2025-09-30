# MemVid Scripts

Questa cartella contiene script per avviare MemVid in diverse modalità.

## 🐳 Script Docker: `restart-docker.sh`

**Raccomandato per la maggior parte degli usi**

### Utilizzo base:
```bash
# Avvio standard con Docker
./scripts/restart-docker.sh

# Forza rebuild dei container
./scripts/restart-docker.sh --build

# Mostra i log in tempo reale
./scripts/restart-docker.sh --logs

# Solo ferma i servizi
./scripts/restart-docker.sh --stop
```

### Vantaggi:
- ✅ ffmpeg preinstallato
- ✅ Ambiente isolato e consistente
- ✅ Setup semplice (solo Docker richiesto)
- ✅ Health checks automatici

### Requisiti:
- Docker Desktop installato e avviato
- File `.env` con API keys (creato automaticamente)

---

## 💻 Script Locale: `restart-local.sh`

**Per sviluppo avanzato con hot reload**

### Utilizzo base:
```bash
# Avvio locale (richiede dipendenze installate)
./scripts/restart-local.sh --local

# Installa dipendenze automaticamente
./scripts/restart-local.sh --local --pip --npm

# Solo ferma i servizi
./scripts/restart-local.sh --stop
```

### Vantaggi:
- ✅ Hot reload più veloce
- ✅ Debug diretto dei processi
- ✅ Meno uso di risorse

### Requisiti:
- Python 3.11+ installato
- Node.js installato
- **ffmpeg installato** (`brew install ffmpeg`)
- Virtual environment configurato

---

## 🔄 Passaggio tra modalità

### Da Docker a Locale:
```bash
./scripts/restart-docker.sh --stop
./scripts/restart-local.sh --local --pip --npm
```

### Da Locale a Docker:
```bash
./scripts/restart-local.sh --stop
./scripts/restart-docker.sh
```

---

## 🚨 Risoluzione problemi

### "Port already in use":
```bash
# Lo script gestisce automaticamente, ma se necessario:
lsof -ti tcp:4000 | xargs kill -9  # Frontend
lsof -ti tcp:9000 | xargs kill -9  # Backend
```

### "Docker daemon not running":
1. Apri Docker Desktop
2. Aspetta che si avvii completamente
3. Riprova

### "ffmpeg not found" (solo locale):
```bash
# Installa ffmpeg con Homebrew
brew install ffmpeg
```

### Controllare lo stato:
```bash
# Docker
docker-compose ps
docker-compose logs

# Locale
lsof -i :4000  # Frontend
lsof -i :9000  # Backend
```

---

## 📁 File generati

### Docker:
- Container: `memvid-backend-1`, `memvid-frontend-1`
- Volumi: `./backend/data` (persistente)

### Locale:
- Logs: `./logs/backend.log`, `./logs/frontend.log`
- PIDs: `./logs/backend.pid`, `./logs/frontend.pid`
- Virtual env: `./backend/.venv`
- Node modules: `./frontend/node_modules`

---

## 🎯 Raccomandazioni

- **Uso normale**: `./scripts/restart-docker.sh`
- **Sviluppo intensivo**: `./scripts/restart-local.sh --local` (dopo aver installato ffmpeg)
- **Prima volta**: Sempre Docker per testare che tutto funzioni