import os
import sys
import threading
import time
import argparse
from pathlib import Path
from dotenv import load_dotenv

# Carica variabili da .env e silenzia i log gRPC prima di importare memvid/Google SDK
load_dotenv()
os.environ.setdefault("GRPC_VERBOSITY", "ERROR")
os.environ.setdefault("GRPC_PYTHON_LOG_LEVEL", "ERROR")

from memvid import MemvidEncoder, MemvidChat, MemvidRetriever, LLMClient


class Spinner:
    symbols = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(self, message: str = ""):
        self.message = message
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._spin, daemon=True)

    def _spin(self):
        i = 0
        while not self._stop.is_set():
            sym = self.symbols[i % len(self.symbols)]
            sys.stdout.write(f"\r{sym} {self.message}")
            sys.stdout.flush()
            i += 1
            time.sleep(0.08)
        # pulisci la riga alla fine
        sys.stdout.write("\r" + " " * (len(self.message) + 4) + "\r")
        sys.stdout.flush()

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self._stop.set()
        self._thread.join()

# (già caricato in alto prima degli import per silenziare i log gRPC)


def ensure_output_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def build_demo_memory(video_path: Path, index_path: Path) -> None:
    """Build a tiny demo memory if files are missing."""
    chunks = [
        "La NASA, l'agenzia spaziale statunitense, è stata fondata nel 1958 per coordinare i programmi civili di esplorazione e ricerca nello spazio, accelerando lo sviluppo tecnologico durante la corsa allo spazio.",
        "La missione Apollo 11, con gli astronauti Neil Armstrong e Buzz Aldrin, è atterrata sulla superficie lunare il 20 luglio 1969, segnando il primo sbarco umano sulla Luna e un traguardo storico per l'umanità.",
        "La Stazione Spaziale Internazionale (ISS), laboratorio orbitante in microgravità, è stata avviata nel 1998 come progetto congiunto tra NASA, Roscosmos, ESA, JAXA e CSA per ricerca scientifica e cooperazione internazionale.",
    ]

    encoder = MemvidEncoder()
    encoder.add_chunks(chunks)
    with Spinner("Costruzione memoria (download/indicizzazione in corso)..."):
        encoder.build_video(str(video_path), str(index_path))


def demo_chat(video_path: Path, index_path: Path) -> None:
    print("\n=== Demo: Chat con la memoria ===")
    chat = MemvidChat(str(video_path), str(index_path))
    question = "Quando l'uomo è sbarcato sulla Luna?"
    with Spinner("Generazione risposta..."):
        response = chat.chat(question)
    print(f"Q: {question}\nA: {response}")


def demo_search(video_path: Path, index_path: Path) -> None:
    print("\n=== Demo: Ricerca semantica ===")
    retriever = MemvidRetriever(str(video_path), str(index_path))
    with Spinner("Ricerca in corso..."):
        results = retriever.search("Apollo 11", top_k=3)
    for i, r in enumerate(results, start=1):
        print(f"{i}. {r}")

def run_interactive_chat(video_path: Path, index_path: Path, provider: str | None, model: str | None, api_key: str | None) -> None:
    print("\n=== Chat Interattiva ===")
    if provider:
        print(f"Provider LLM: {provider}")
    if model:
        print(f"Modello: {model}")
    if not api_key:
        print("Nota: nessuna API key fornita — verrà usato il fallback solo-contesto se necessario.")

    chat = MemvidChat(
        str(video_path),
        str(index_path),
        llm_provider=provider or 'google',
        llm_model=model,
        llm_api_key=api_key,
    )
    chat.interactive_chat()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Demo Memvid: build, ricerca e chat (anche interattiva)")
    p.add_argument("--interactive", action="store_true", help="Avvia la chat interattiva dopo il setup")
    p.add_argument("--rebuild", action="store_true", help="Ricostruisce sempre la memoria di esempio")
    p.add_argument("--provider", choices=["google", "openai", "anthropic"], help="Provider LLM da usare per la chat")
    p.add_argument("--model", help="Nome modello LLM (opzionale)")
    p.add_argument("--api-key", dest="api_key", help="API key da usare per il provider scelto")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    out_dir = Path("output")
    ensure_output_dir(out_dir)
    video_path = out_dir / "space.mp4"
    index_path = out_dir / "space_index.json"

    if args.rebuild or (not video_path.exists() or not index_path.exists()):
        print("Costruisco la memoria video di esempio...")
        build_demo_memory(video_path, index_path)
    else:
        print("Memoria video già presente. Salto la fase di build.")

    demo_search(video_path, index_path)
    demo_chat(video_path, index_path)

    if args.interactive:
        # Provider effettivo (default a google se non specificato)
        provider_effective = args.provider or 'google'

        # API key: CLI > .env > ambiente
        api_key = args.api_key
        if api_key is None:
            env_map = {
                'google': 'GOOGLE_API_KEY',
                'openai': 'OPENAI_API_KEY',
                'anthropic': 'ANTHROPIC_API_KEY',
            }
            env_var = env_map.get(provider_effective)
            if env_var:
                api_key = os.getenv(env_var)

        run_interactive_chat(video_path, index_path, provider_effective, args.model, api_key)
    else:
        # Avvio automatico chat interattiva se un provider LLM è disponibile e con chiave
        provider_effective = args.provider or 'google'
        available = provider_effective in LLMClient.list_available_providers()
        if available:
            env_map = {
                'google': 'GOOGLE_API_KEY',
                'openai': 'OPENAI_API_KEY',
                'anthropic': 'ANTHROPIC_API_KEY',
            }
            env_var = env_map.get(provider_effective)
            api_key = None
            if env_var:
                api_key = os.getenv(env_var)

            if api_key:
                print(f"\nRilevato provider LLM '{provider_effective}' con chiave API: avvio chat interattiva...")
                run_interactive_chat(video_path, index_path, provider_effective, args.model, api_key)
            else:
                # Nessuna chiave: non avviare automaticamente
                pass


if __name__ == "__main__":
    main()
