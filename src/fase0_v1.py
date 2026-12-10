"""
fase0.py - FASE 0: chiarimento della richiesta rispetto alle capability disponibili.

Primo prototipo (25 novembre 2026). Risponde al primo commento del professore:
"Is the request clear with respect to the available tools?"

Cosa fa, in ordine:
  1. ANALISI      l'LLM legge la richiesta e il catalogo delle capability (i tool in src/tools/)
                  e risponde a: quali capability servono (Q1), la richiesta e' chiara rispetto
                  a queste capability (Q2), quali sarebbero i passi (Q3), note su quanti droni (Q4).
  2. DOMANDE      se la richiesta non e' chiara, fa le domande all'operatore nel terminale
                  e ripete l'analisi con le risposte (al massimo MAX_ROUNDS volte).
  3. RISCRITTURA  l'LLM trasforma richiesta + risposte in una descrizione di processo ben definita,
                  nello stile che NL2ProcessOps si aspetta.
  4. VERIFICA     sulla descrizione riscritta usa l'estrazione dei task e il tool retrieval di
                  NL2ProcessOps e classifica ogni task in tre zone: SICURO / INCERTO / NESSUN TOOL.
  5. CODICE       (facoltativo) passa la descrizione a NL2ProcessOps, che genera lo script Python.

Ogni sessione viene salvata in src/fase0_runs/ come file Markdown (utile per il diario e le slide).

Uso, da dentro src/:
    python fase0.py
    python fase0.py "Look into this area."
"""
import datetime
import json
import os
import re
import sys

from termcolor import colored

from llm_config import LLM_MODEL, PROVIDER, get_api_key, get_embeddings, get_llm
from TasksModelLLM import MermaidLLM
from TasksPreProcessingLLM import TaskRetrieverLLM
from ToolsManagerDB import ToolStore

# --------------------------------------------------------------------------- impostazioni
MAX_ROUNDS = 3                 # quanti giri di domande al massimo
SAFE_THRESHOLD = 0.45          # distanza sotto cui il tool e' considerato SICURO
UNCERTAIN_THRESHOLD = 0.65     # tra SAFE e questa soglia: INCERTO; sopra: NESSUN TOOL
TOP_K = 3                      # candidati mostrati per ogni task nella verifica
RUNS_DIR = "fase0_runs"

# --------------------------------------------------------------------------- prompt
ANALYSIS_SYSTEM = """You are the mission-analysis component of a system that turns an operator's request
into an executable process for a fleet of drones (and, possibly, other devices).

You receive:
- the CATALOG of the capabilities (tools) that are available. Each tool is an elementary action.
- the operator's REQUEST, which may be vague or high-level (a goal, not a list of steps).
- the DIALOGUE so far: questions already asked to the operator and the answers received.

Your job is to decide whether the request is clear WITH RESPECT TO THE AVAILABLE CAPABILITIES,
i.e. whether we know enough to write a step-by-step process that uses only these tools.

Rules:
- Use ONLY tool names that appear in the catalog. Never invent tools.
- Ignore tools that are clearly unrelated to the request (the catalog also contains tools of other domains).
- Decompose the goal into elementary steps at the level of the tools (take off, fly, capture, detect, notify...).
- missing_information = facts needed to run those steps that the request and the dialogue do not give
  (e.g. which area exactly, what to look for, day or night, what to do when something is found,
  when the mission ends, how many drones are available). For each one propose a reasonable default.
- uncovered_parts = parts of the request that NO tool in the catalog can perform.
- Ask at most 3 questions, the most important first, and only questions whose answer changes the process.
  Do not ask again something the operator already answered. If the operator said to decide, use the default.
- clarity is "clear" only when the process can be written without guessing important facts; then questions is [].
- multi_drone_notes: which steps could be split among several drones working in parallel, and what
  information is needed to decide how many drones to use.

Answer ONLY with a JSON object with exactly these keys:
{
  "goal": "one-sentence restatement of what the operator wants",
  "relevant_capabilities": [{"tool": "ToolName", "role": "why it is needed"}],
  "draft_steps": ["step 1 ...", "step 2 ..."],
  "missing_information": [{"item": "...", "why": "...", "default": "..."}],
  "uncovered_parts": ["..."],
  "multi_drone_notes": "...",
  "clarity": "clear" | "partially_clear" | "unclear",
  "questions": ["..."]
}"""

REWRITE_SYSTEM = """You write process descriptions for a process-generation system (NL2ProcessOps).
That system expects a WELL-DEFINED process: a single paragraph in plain English that describes,
in order, the concrete steps, the conditions (if/else), the loops and the parallel parts, with the values
needed to execute them. Each step must correspond to one elementary action available in the catalog;
describe the action in words close to the catalog descriptions (you may mention the tool name in brackets).

Use the operator's request, the dialogue (questions and answers) and, for anything still open,
the default assumptions of the last analysis. Do not add steps that no tool can perform.

Answer ONLY with a JSON object:
{
  "process_description": "the paragraph",
  "assumptions": ["assumption made because the operator did not specify it", "..."]
}"""


# --------------------------------------------------------------------------- utilita'
def parse_json(text):
    """Estrae il primo oggetto JSON dalla risposta dell'LLM (tollera ```json ... ```)."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def build_catalog(store):
    """Catalogo delle capability, letto dagli stessi tool che usa NL2ProcessOps."""
    catalog = []
    for cls in store.classes_tools:
        d = cls.description
        catalog.append({
            "tool": cls.__name__,
            "actor": d["actor"],
            "description": d["description"],
            "details": d["more details"],
            "inputs": d["input_parameters"],
            "outputs": d["output_parameters"],
        })
    return catalog


def zone(distance):
    if distance < SAFE_THRESHOLD:
        return "SICURO"
    if distance < UNCERTAIN_THRESHOLD:
        return "INCERTO"
    return "NESSUN TOOL"


ZONE_COLOR = {"SICURO": "green", "INCERTO": "yellow", "NESSUN TOOL": "red"}


def dialogue_text(dialogue):
    if not dialogue:
        return "(no questions asked yet)"
    return "\n".join(f"Q: {q}\nA: {a}" for q, a in dialogue)


class Log:
    """Raccoglie la sessione e la salva in Markdown."""

    def __init__(self, request):
        self.lines = [f"# Fase 0 - sessione del {datetime.datetime.now():%d/%m/%Y %H:%M}",
                      "", f"- Modello: `{LLM_MODEL}` ({PROVIDER})",
                      f"- Soglie zone: sicuro < {SAFE_THRESHOLD}, incerto < {UNCERTAIN_THRESHOLD}",
                      "", "## Richiesta dell'operatore", "", f"> {request}", ""]

    def add(self, *lines):
        self.lines.extend(lines)

    def save(self):
        os.makedirs(RUNS_DIR, exist_ok=True)
        path = os.path.join(RUNS_DIR, f"{datetime.datetime.now():%Y%m%d_%H%M%S}.md")
        with open(path, "w") as f:
            f.write("\n".join(self.lines) + "\n")
        return path


def show_analysis(a, log, round_n):
    print(colored(f"\n=== ANALISI (giro {round_n}) ===", "cyan", attrs=["bold"]))
    print(colored("Obiettivo: ", "cyan") + a.get("goal", ""))
    log.add(f"## Analisi - giro {round_n}", "", f"**Obiettivo:** {a.get('goal', '')}", "")

    print(colored("\nQ1 - Capability rilevanti:", "cyan"))
    log.add("**Q1 - Capability rilevanti**", "")
    for c in a.get("relevant_capabilities", []):
        print(f"   - {c.get('tool')}: {c.get('role')}")
        log.add(f"- `{c.get('tool')}`: {c.get('role')}")

    print(colored("\nQ3 - Bozza dei passi:", "cyan"))
    log.add("", "**Q3 - Bozza dei passi**", "")
    for i, s in enumerate(a.get("draft_steps", []), 1):
        print(f"   {i}. {s}")
        log.add(f"{i}. {s}")

    print(colored(f"\nQ2 - Chiarezza: {a.get('clarity', '?')}", "cyan"))
    log.add("", f"**Q2 - Chiarezza:** `{a.get('clarity', '?')}`", "", "Informazioni mancanti:", "")
    for m in a.get("missing_information", []):
        print(f"   - manca: {m.get('item')}  (default: {m.get('default')})")
        log.add(f"- {m.get('item')} - perche': {m.get('why')} - default: {m.get('default')}")
    uncovered = a.get("uncovered_parts", [])
    if uncovered:
        print(colored("   Parti non coperte da nessun tool:", "red"))
        log.add("", "Parti non coperte da nessun tool:", "")
        for u in uncovered:
            print(colored(f"   - {u}", "red"))
            log.add(f"- {u}")

    print(colored("\nQ4 - Note su piu' droni: ", "cyan") + a.get("multi_drone_notes", ""))
    log.add("", f"**Q4 - Note su piu' droni:** {a.get('multi_drone_notes', '')}", "")


# --------------------------------------------------------------------------- fasi
def analyse(llm, catalog_json, request, dialogue):
    messages = [("system", ANALYSIS_SYSTEM),
                ("human", f"CATALOG:\n{catalog_json}\n\nREQUEST:\n{request}\n\n"
                          f"DIALOGUE:\n{dialogue_text(dialogue)}")]
    return parse_json(llm.invoke(messages).content)


def rewrite(llm, catalog_json, request, dialogue, last_analysis):
    defaults = json.dumps(last_analysis.get("missing_information", []), indent=1)
    messages = [("system", REWRITE_SYSTEM),
                ("human", f"CATALOG:\n{catalog_json}\n\nREQUEST:\n{request}\n\n"
                          f"DIALOGUE:\n{dialogue_text(dialogue)}\n\n"
                          f"DEFAULT ASSUMPTIONS FROM THE LAST ANALYSIS:\n{defaults}")]
    return parse_json(llm.invoke(messages).content)


def verify(description, store, key, log):
    """Usa i componenti di NL2ProcessOps (estrazione task + retrieval) sulla descrizione riscritta."""
    print(colored("\n=== VERIFICA con NL2ProcessOps (task + tool retrieval) ===", "cyan", attrs=["bold"]))
    out = MermaidLLM(LLM_MODEL, key).get_chain().invoke({"input": description})
    tasks = TaskRetrieverLLM(LLM_MODEL, key).get_chain().invoke({"input": description, "tasks": out["tasks"]})
    try:
        task_list = json.loads(tasks)
    except json.JSONDecodeError:
        import ast
        task_list = ast.literal_eval(tasks)

    log.add("## Verifica (task estratti da NL2ProcessOps e tool retrieval)", "",
            "```mermaid", str(out["model"]), "```", "",
            "| Task | Tool piu' vicino | Distanza | Zona | Altri candidati |", "|---|---|---|---|---|")
    counts = {"SICURO": 0, "INCERTO": 0, "NESSUN TOOL": 0}
    for task in task_list:
        res = store.db.similarity_search_with_score(task, k=TOP_K)
        best_name, best_d = res[0][0].page_content.split(" ")[0], res[0][1]
        z = zone(best_d)
        counts[z] += 1
        others = ", ".join(f"{d.page_content.split(' ')[0]} ({s:.2f})" for d, s in res[1:])
        print(f"   {task}")
        print("      -> " + colored(f"{best_name} ({best_d:.3f}) {z}", ZONE_COLOR[z]) + f"   altri: {others}")
        log.add(f"| {task} | `{best_name}` | {best_d:.3f} | {z} | {others} |")
    summary = ", ".join(f"{k}: {v}" for k, v in counts.items())
    print(colored(f"\n   Riepilogo: {summary}", "cyan"))
    log.add("", f"**Riepilogo:** {summary}", "")
    return counts


def generate_code(description, key, log):
    from ProcessLLM import ProcessLLM
    print(colored("\n=== GENERAZIONE DEL CODICE con NL2ProcessOps ===", "cyan", attrs=["bold"]))
    res = ProcessLLM(LLM_MODEL, key).get_chain().invoke({"input": description})
    print(colored(str(res), "blue"))
    print(colored("Codice salvato in llm_process_code.py (eseguibile con: python llm_process_code.py)", "green"))
    log.add("## Codice generato da NL2ProcessOps", "", "```python", str(res), "```", "")


# --------------------------------------------------------------------------- main
def main():
    key = get_api_key()
    llm = get_llm(LLM_MODEL, key, 0)
    if PROVIDER == "openai":
        llm = llm.bind(response_format={"type": "json_object"})

    store = ToolStore(key)
    store.embed_tools(get_embeddings())
    catalog = build_catalog(store)
    catalog_json = json.dumps(catalog, indent=1)
    print(colored(f"Catalogo caricato: {len(catalog)} capability da src/tools/", "green"))

    if len(sys.argv) > 1:
        request = " ".join(sys.argv[1:])
    else:
        print(colored("Richiesta dell'operatore:", "green"))
        request = input("> ").strip()

    log = Log(request)
    dialogue = []
    analysis = None
    for round_n in range(1, MAX_ROUNDS + 1):
        analysis = analyse(llm, catalog_json, request, dialogue)
        show_analysis(analysis, log, round_n)
        questions = analysis.get("questions", [])
        if analysis.get("clarity") == "clear" or not questions:
            print(colored("\nLa richiesta e' chiara rispetto alle capability disponibili.", "green"))
            break
        if round_n == MAX_ROUNDS:
            print(colored("\nRaggiunto il numero massimo di giri: si procede con le assunzioni di default.", "yellow"))
            break
        print(colored("\nDomande per l'operatore (Invio = usa il default, 'fine' = procedi subito):", "green"))
        log.add(f"### Domande e risposte - giro {round_n}", "")
        stop = False
        for q in questions:
            answer = input(colored(f"  ? {q}\n  > ", "green")).strip()
            if answer.lower() == "fine":
                stop = True
                break
            if answer == "":
                answer = "Not specified: decide using the default assumption."
            dialogue.append((q, answer))
            log.add(f"- **D:** {q}", f"  **R:** {answer}")
        log.add("")
        if stop:
            break

    result = rewrite(llm, catalog_json, request, dialogue, analysis)
    description = result.get("process_description", "")
    print(colored("\n=== DESCRIZIONE DEL PROCESSO BEN DEFINITA (input per NL2ProcessOps) ===", "cyan", attrs=["bold"]))
    print(description)
    log.add("## Descrizione del processo ben definita", "", description, "")
    if result.get("assumptions"):
        print(colored("\nAssunzioni fatte:", "cyan"))
        log.add("Assunzioni fatte:", "")
        for a in result["assumptions"]:
            print(f"   - {a}")
            log.add(f"- {a}")
        log.add("")

    verify(description, store, key, log)

    if input(colored("\nGenerare il codice con NL2ProcessOps? (s/n) ", "green")).strip().lower() == "s":
        generate_code(description, key, log)

    path = log.save()
    print(colored(f"\nSessione salvata in {path}", "green"))


if __name__ == "__main__":
    main()
