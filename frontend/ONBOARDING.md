# MemVid Studio - Onboarding Interattivo

## Panoramica

MemVid Studio ora include un sistema di onboarding interattivo completo basato su **react-joyride** che guida i nuovi utenti attraverso tutte le funzionalità dell'applicazione.

## Funzionalità Implementate

### 🎯 Tour Guidato Intelligente

Il tour si adatta dinamicamente al contenuto e allo stato dell'applicazione:

- **Tour automatico**: Si avvia automaticamente per i nuovi utenti
- **Step dinamici**: Mostra contenuti diversi in base alle fonti caricate, elaborazione attiva, video disponibile
- **Tour on-demand**: Riavviabile in qualsiasi momento dal pulsante aiuto

### 📋 Step del Tour

1. **Dashboard e Dataset** - Configurazione iniziale del workspace
2. **Gestione Fonti** - Overview delle modalità di input (testo/documenti)
3. **Input Testo Rapido** - Come aggiungere note veloci
4. **Caricamento Documenti** - Supporto multi-formato
5. **Elenco Fonti** - (Se presenti) Gestione ordine drag & drop
6. **Elaborazione** - Creazione memory video e indice
7. **Video Preview** - (Se disponibile) Anteprima del risultato
8. **Topic Estratti** - (Se presenti) Argomenti identificati automaticamente
9. **Chat Interattiva** - Interrogazione con citazioni
10. **Messaggi Chat** - (Se presenti) Come leggere le risposte
11. **Completamento** - Riassunto e next steps

### 🎨 Componenti Sviluppati

#### `OnboardingTour.js`
- Gestisce la logica del tour con react-joyride
- Step dinamici basati sullo stato dell'app
- Styling personalizzato e localizzazione italiana
- Contenuti informativi con tips e suggerimenti

#### `HelpButton.js`
- Pulsante aiuto con dropdown informativo
- Quick reference delle funzionalità principali
- Riavvio del tour on-demand
- Link alla documentazione ufficiale

### 🔧 Classi CSS per Tour

Tutti gli elementi chiave dell'interfaccia hanno classi CSS specifiche:

```css
.tour-dataset        /* Header e configurazione dataset */
.tour-upload         /* Sezione gestione fonti */
.tour-text-input     /* Area input testo rapido */
.tour-file-input     /* Area caricamento file */
.tour-sources-list   /* Lista fonti caricate */
.tour-build          /* Sezione elaborazione */
.tour-process-btn    /* Pulsante "Elabora fonti" */
.tour-video-section  /* Preview video */
.tour-toggle-video   /* Pulsante mostra/nascondi video */
.tour-topics         /* Sezione topic estratti */
.tour-chat           /* Sezione chat */
.tour-chat-messages  /* Area messaggi chat */
.tour-reset-chat     /* Pulsante reset chat */
```

### 💾 Persistenza

- Il completamento del tour viene salvato in `localStorage`
- Chiave: `memvid-tour-seen`
- I nuovi utenti vedono il tour automaticamente dopo 1 secondo

### 🌐 Localizzazione

Tutti i testi del tour sono in italiano con:
- Terminologia tecnica appropriata
- Suggerimenti pratici e pro tips
- Spiegazioni chiare delle funzionalità avanzate

## Uso

### Per Utenti
1. **Primo accesso**: Il tour si avvia automaticamente
2. **Tour manuale**: Clicca il pulsante `?` nell'header → "Avvia tour guidato"
3. **Navigazione**: Usa "Avanti"/"Indietro" per navigare gli step
4. **Interruzione**: "Salta tour" per terminare in anticipo

### Per Sviluppatori

#### Aggiungere nuovi step
Modifica `getSteps()` in `OnboardingTour.js`:

```javascript
baseSteps.push({
  target: '.my-new-element',
  title: '🔧 Nuova Funzionalità',
  content: (
    <div className="space-y-2">
      <p>Descrizione della funzionalità...</p>
    </div>
  ),
  placement: 'bottom'
})
```

#### Nuovi selettori CSS
Aggiungi la classe `tour-*` agli elementi JSX che vuoi includere nel tour.

#### Step condizionali
Usa lo stato dell'app per mostrare step solo quando rilevante:

```javascript
if (someCondition) {
  baseSteps.push({...})
}
```

## Dipendenze

- `react-joyride`: ^2.7.0 (già installata)
- Componenti shadcn/ui esistenti
- Nessuna dipendenza aggiuntiva richiesta

## Configurazione Avanzata

Il tour è configurato con:
- **Z-index**: 10000 (sopra tutti gli altri elementi)
- **Overlay**: Semi-trasparente per focus
- **Spotlight**: Evidenziazione degli elementi target
- **Scroll automatico**: Agli elementi fuori viewport
- **Skip abilitato**: Per utenti esperti

## Contributi

Per estendere o modificare il tour:
1. Aggiungi nuove classi CSS agli elementi target
2. Implementa step aggiuntivi in `OnboardingTour.js`
3. Testa con stati diversi dell'applicazione
4. Aggiorna la documentazione

---

💡 **Suggerimento**: Il tour è progettato per essere educativo ma non invadente. Gli utenti esperti possono saltarlo facilmente, mentre i nuovi utenti ricevono una guida completa.