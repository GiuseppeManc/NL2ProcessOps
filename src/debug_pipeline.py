"""
debug_pipeline.py - esegue NL2ProcessOps una fase alla volta e stampa
tutti i risultati intermedi (modello Mermaid, task, task riformulati,
tool trovati con la loro distanza).

Versione Gemini + embedding locali: modelli e chiave si configurano in llm_config.py.

Uso: copia questo file in NL2ProcessOps/src/ e lancia, da dentro src/:
    python debug_pipeline.py
"""
import ast

from llm_config import (LLM_MODEL, get_api_key, get_embeddings,
                        FIRST_MATCH_THRESHOLD, OTHER_MATCH_THRESHOLD)
from TasksModelLLM import MermaidLLM
from TasksPreProcessingLLM import TaskRetrieverLLM
from ToolsManagerDB import ToolStore

K = 4  # quanti tool candidati mostrare per task

key = get_api_key()
desc = input("Process description: ")

# Fase 1 - Tasks-Model extractor
out = MermaidLLM(LLM_MODEL, key).get_chain().invoke({"input": desc})
print("\n=== 1. MODELLO MERMAID ===\n", out["model"])
print("\n=== 1. TASK ESTRATTI ===\n", out["tasks"])

# Fase 2 - Tasks pre-processing
tasks = TaskRetrieverLLM(LLM_MODEL, key).get_chain().invoke(
    {"input": desc, "tasks": out["tasks"]})
print("\n=== 2. TASK RIFORMULATI ===\n", tasks)

# Fase 3 - Tools retriever (tutti i candidati, non solo quelli sopra soglia)
store = ToolStore(key)
store.embed_tools(get_embeddings())
print("\n=== 3. TOOL CANDIDATI (distanza: piu' bassa = piu' simile) ===")
print(f"    soglie attuali: primo risultato < {FIRST_MATCH_THRESHOLD}, successivi <= {OTHER_MATCH_THRESHOLD}")
for task in ast.literal_eval(tasks):
    print(f"\nTask: {task}")
    for i, (doc, score) in enumerate(store.db.similarity_search_with_score(task, k=K)):
        name = doc.page_content.split(" ")[0]
        kept = (i == 0 and score < FIRST_MATCH_THRESHOLD) or (i > 0 and score <= OTHER_MATCH_THRESHOLD)
        print(f"   {name:28} {score:.3f}  {'TENUTO' if kept else 'scartato'}")
    accepted = store.search(task)["output"]
    if not accepted:
        print("   -> nessun tool accettato: nella pipeline questo task viene ignorato")
