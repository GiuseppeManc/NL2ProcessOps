"""
llm_config.py - configurazione centralizzata di LLM ed embedding.

Versione per la tesi:
  - LLM: OpenAI (default) oppure Gemini, si sceglie con PROVIDER qui sotto
  - Embedding: FastEmbed (modello locale, gratuito, gira sul Mac) per il retrieval dei tool

Le chiavi stanno nel file .env (cartella NL2ProcessOps):
    OPENAI_API_KEY=...
    GOOGLE_API_KEY=...
I file originali del repository sono in src_originale_openai/.
"""
import os

import dotenv
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings

dotenv.load_dotenv()

PROVIDER = "openai"   # "openai" oppure "gemini"

OPENAI_MODEL = "gpt-4o-mini"
GEMINI_MODEL = "gemini-3.8-flash"
LLM_MODEL = OPENAI_MODEL if PROVIDER == "openai" else GEMINI_MODEL

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"  # modello di embedding locale

# Quante volte riprovare una richiesta fallita (default della libreria: 6).
MAX_RETRIES = 2

# Soglie del tool retrieval (distanza: piu' bassa = piu' simile).
# Valori originali del codice: 0.5 per il primo risultato, 0.3 per i successivi.
FIRST_MATCH_THRESHOLD = 0.55   # il primo tool e' tenuto se distanza < questa soglia
OTHER_MATCH_THRESHOLD = 0.3   # gli altri tool sono tenuti se distanza <= questa soglia


def get_api_key():
    """Legge dal file .env la chiave del provider scelto."""
    if PROVIDER == "openai":
        return os.getenv("OPENAI_API_KEY")
    return os.getenv("GOOGLE_API_KEY")


def get_llm(model=None, api_key=None, temperature=0):
    """Restituisce il modello di chat usato da tutti i componenti della pipeline."""
    if PROVIDER == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model or LLM_MODEL, api_key=api_key or get_api_key(),
                          temperature=temperature, max_retries=MAX_RETRIES)
    from langchain_google_genai import ChatGoogleGenerativeAI
    return ChatGoogleGenerativeAI(model=model or LLM_MODEL, google_api_key=api_key or get_api_key(),
                                  temperature=temperature, max_retries=MAX_RETRIES)


def get_embeddings():
    """Restituisce il modello di embedding usato per il retrieval dei tool."""
    return FastEmbedEmbeddings(model_name=EMBEDDING_MODEL)
