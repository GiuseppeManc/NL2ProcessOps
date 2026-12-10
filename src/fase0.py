"""
fase0.py - FASE 0: chiarimento della richiesta rispetto alle capability disponibili.

Versione 2.1 (28 novembre 2026). La versione 1 (25-26/11) e' salvata in fase0_v1.py.

Cosa fa, in ordine:
  1. ANALISI      l'LLM legge la richiesta e il catalogo (src/tools/) e risponde a Q1 (capability),
                  Q2 (chiarezza), Q3 (passi), Q4 (piu' droni). NOVITA' v2: compila una CHECKLIST DI
                  MISSIONE (area, target, giorno/notte e sensore, n. droni, azione al ritrovamento,
                  condizione di fine) e indica le CAPABILITY CHIAVE senza cui l'obiettivo non e' raggiunto.
  2. DOMANDE      domande all'operatore per ogni voce mancante della checklist (max 4 per giro),
                  anche all'ultimo giro (v1: all'ultimo giro nessuna domanda).
  3. RISCRITTURA  descrizione di processo ben definita, FEDELE all'obiettivo: conserva percezione e
                  rilevamento, i default sono valori di parametri e non nuove azioni.
  4. FEDELTA'     NOVITA' v2: le capability chiave devono comparire nel processo; se ne manca qualcuna
                  la riscrittura viene ripetuta una volta indicando cosa manca.
  5. VERIFICA     estrazione dei task + retrieval di NL2ProcessOps; zone SICURO / INCERTO / NESSUN TOOL.
                  NOVITA' v2: i task di solo controllo di flusso ("continue to the next waypoint") sono
                  marcati CONTROLLO e non contati; i tool INCERTI vengono fatti confermare all'operatore.
  6. CODICE       (facoltativo) NL2ProcessOps genera lo script. NOVITA' v2: i tool SICURI e quelli
                  INCERTI confermati sono passati direttamente a ProcessLLM (niente piu' tool usati
                  senza import per colpa della soglia 0.55), con la descrizione completa (tipi di ritorno).
  7. VALIDAZIONE  NOVITA' v2: controllo del codice generato (ogni X.call importato, numero di argomenti,
                  esecuzione a secco con timeout e time.sleep disattivato). Codice e esito salvati in fase0_runs/.

Uso, da dentro src/:
    python fase0.py
    python fase0.py "Look into this area."
"""
import ast
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

from termcolor import colored

from llm_config import LLM_MODEL, PROVIDER, get_api_key, get_embeddings, get_llm
from TasksModelLLM import MermaidLLM
from TasksPreProcessingLLM import TaskRetrieverLLM
from ToolsManagerDB import ToolStore

# --------------------------------------------------------------------------- impostazioni
MAX_ROUNDS = 3                 # quanti giri di domande al massimo
MAX_QUESTIONS = 4              # domande per giro
SAFE_THRESHOLD = 0.45          # distanza sotto cui il tool e' considerato SICURO
UNCERTAIN_THRESHOLD = 0.65     # tra SAFE e questa soglia: INCERTO; sopra: NESSUN TOOL
TOP_K = 3                      # candidati mostrati per ogni task nella verifica
DRY_RUN_TIMEOUT = 30           # secondi per l'esecuzione a secco del codice generato
RUNS_DIR = "fase0_runs"

CHECKLIST_ITEMS = ["area", "target", "time_of_day_and_sensor", "number_of_drones",
                   "action_when_found", "end_condition"]

# frasi tipiche dei task di solo controllo di flusso (non sono azioni dei droni)
CONTROL_FLOW = re.compile(r"^\s*(continue|repeat|proceed|go on|move on|loop|iterate|end|stop|finish|"
                          r"wait for the|check if all|if all)\b|\bnext waypoint\b|\bend the (mission|process)\b",
                          re.IGNORECASE)

# --------------------------------------------------------------------------- prompt
ANALYSIS_SYSTEM = """You are the mission-analysis component of a system that turns an operator's request
into an executable process for a fleet of drones (and, possibly, other devices).

You receive:
- the CATALOG of the capabilities (tools) that are available. Each tool is an elementary action.
- the operator's REQUEST, which may be vague or high-level (a goal, not a list of steps).
- the DIALOGUE so far: questions already asked to the operator and the answers received.

Your job is to decide whether the request is clear WITH RESPECT TO THE AVAILABLE CAPABILITIES,
i.e. whether we know enough to write a step-by-step process that uses only these tools.

MISSION CHECKLIST - for every drone mission these facts must be known:
- area: where exactly (coordinates or a precise polygon)
- target: what to look for or observe (people, vehicles, anything unusual...) - this is the PURPOSE
- time_of_day_and_sensor: day or night, therefore normal camera or thermal camera
- number_of_drones: how many drones are available / should be used
- action_when_found: what to do when the target is detected (record, notify, hover, stream, track...)
- end_condition: when the mission ends (area fully covered, target found, battery level, time limit)
For each item write status "known" (given by the request or the dialogue, quote it), "default"
(the operator explicitly said to decide) or "missing".

Rules:
- Use ONLY tool names that appear in the catalog. Never invent tools.
- Ignore tools that are clearly unrelated to the request (the catalog also contains tools of other domains).
- Decompose the goal into elementary steps at the level of the tools (take off, fly, capture, detect, notify...).
- A request to "look into", "check", "monitor", "search" an area ALWAYS implies sensing (capture images)
  and detection: the drones must look, not only fly.
- key_capabilities = the few tools WITHOUT WHICH THE GOAL IS NOT ACHIEVED (typically the perception and
  detection tools and the action on detection). Navigation-only tools are not enough.
- missing_information = facts needed to run the steps that the request and the dialogue do not give.
  For each one propose a reasonable default. A default is a VALUE (e.g. altitude 50 m), not a new action.
- uncovered_parts = parts of the request that NO tool in the catalog can perform.
- questions: ask one question for EVERY checklist item with status "missing" (most important first),
  at most 4, then other questions only if their answer changes the process. Never ask again something
  the operator already answered. Questions should be short and offer options when useful
  (e.g. "Is the mission by day or by night (normal or thermal camera)?").
- clarity is "clear" only when no checklist item is "missing"; then questions is [].
- multi_drone_notes: which steps could be split among several drones working in parallel
  (e.g. split the area into sectors, one drone per sector), and what is needed to decide how many drones.

Answer ONLY with a JSON object with exactly these keys:
{
  "goal": "one-sentence restatement of what the operator wants, including the purpose",
  "checklist": {"area": {"status": "known|default|missing", "value": "..."}, "target": {...},
                "time_of_day_and_sensor": {...}, "number_of_drones": {...},
                "action_when_found": {...}, "end_condition": {...}},
  "relevant_capabilities": [{"tool": "ToolName", "role": "why it is needed"}],
  "key_capabilities": ["ToolName", "..."],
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
describe the action in words close to the catalog descriptions and ALWAYS write the tool name in brackets,
e.g. "the drone captures an aerial image (CaptureAerialImage)".

FIDELITY RULES - the process must achieve the operator's GOAL, not only be executable:
- Keep every sensing and detection step of the analysis (capture images, detect the target) and the
  action to perform when the target is found. A drone that flies over the area without looking is WRONG.
- Every KEY CAPABILITY listed in the input must appear in the process.
- Defaults and assumptions are VALUES of parameters (altitude, pattern, duration), never extra actions:
  e.g. "coverage duration 30 minutes" is NOT a step "hover for 30 minutes".
- Do not add steps that no tool can perform. Do not add steps the goal does not need.
- Describe the loop over the waypoints explicitly (for each waypoint: fly, capture, detect, if found ...).
- Write the concrete values given by the operator (coordinates, altitude, number of drones).

Use the operator's request, the dialogue (questions and answers), the checklist and, for anything still
open, the default assumptions of the last analysis.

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


ZONE_COLOR = {"SICURO": "green", "INCERTO": "yellow", "NESSUN TOOL": "red", "CONTROLLO": "blue"}


def dialogue_text(dialogue):
    if not dialogue:
        return "(no questions asked yet)"
    return "\n".join(f"Q: {q}\nA: {a}" for q, a in dialogue)


class Log:
    """Raccoglie la sessione e la salva in Markdown."""

    def __init__(self, request):
        self.stamp = f"{datetime.datetime.now():%Y%m%d_%H%M%S}"
        self.lines = [f"# Fase 0 (v2) - sessione del {datetime.datetime.now():%d/%m/%Y %H:%M}",
                      "", f"- Modello: `{LLM_MODEL}` ({PROVIDER})",
                      f"- Soglie zone: sicuro < {SAFE_THRESHOLD}, incerto < {UNCERTAIN_THRESHOLD}",
                      "", "## Richiesta dell'operatore", "", f"> {request}", ""]

    def add(self, *lines):
        self.lines.extend(lines)

    def save(self):
        os.makedirs(RUNS_DIR, exist_ok=True)
        path = os.path.join(RUNS_DIR, f"{self.stamp}.md")
        with open(path, "w") as f:
            f.write("\n".join(self.lines) + "\n")
        return path


def show_analysis(a, log, round_n):
    print(colored(f"\n=== ANALISI (giro {round_n}) ===", "cyan", attrs=["bold"]))
    print(colored("Obiettivo: ", "cyan") + a.get("goal", ""))
    log.add(f"## Analisi - giro {round_n}", "", f"**Obiettivo:** {a.get('goal', '')}", "")

    print(colored("\nChecklist di missione:", "cyan"))
    log.add("**Checklist di missione**", "", "| Voce | Stato | Valore |", "|---|---|---|")
    checklist = a.get("checklist", {}) or {}
    for item in CHECKLIST_ITEMS:
        entry = checklist.get(item, {}) or {}
        status, value = entry.get("status", "missing"), entry.get("value", "")
        color = {"known": "green", "default": "yellow"}.get(status, "red")
        print(f"   - {item}: " + colored(status, color) + (f"  ({value})" if value else ""))
        log.add(f"| {item} | {status} | {value} |")

    print(colored("\nQ1 - Capability rilevanti:", "cyan"))
    log.add("", "**Q1 - Capability rilevanti**", "")
    for c in a.get("relevant_capabilities", []):
        print(f"   - {c.get('tool')}: {c.get('role')}")
        log.add(f"- `{c.get('tool')}`: {c.get('role')}")
    keys = a.get("key_capabilities", [])
    print(colored("   Capability chiave: ", "cyan") + ", ".join(keys))
    log.add("", f"**Capability chiave:** {', '.join(f'`{k}`' for k in keys)}")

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


def rewrite(llm, catalog_json, request, dialogue, last_analysis, feedback=""):
    context = {
        "goal": last_analysis.get("goal", ""),
        "checklist": last_analysis.get("checklist", {}),
        "key_capabilities": last_analysis.get("key_capabilities", []),
        "draft_steps": last_analysis.get("draft_steps", []),
        "default_assumptions": last_analysis.get("missing_information", []),
    }
    human = (f"CATALOG:\n{catalog_json}\n\nREQUEST:\n{request}\n\n"
             f"DIALOGUE:\n{dialogue_text(dialogue)}\n\n"
             f"LAST ANALYSIS:\n{json.dumps(context, indent=1)}")
    if feedback:
        human += f"\n\nPROBLEM WITH YOUR PREVIOUS ANSWER - FIX IT:\n{feedback}"
    messages = [("system", REWRITE_SYSTEM), ("human", human)]
    return parse_json(llm.invoke(messages).content)


def fidelity_missing(description, key_capabilities, tool_names):
    """Capability chiave (esistenti nel catalogo) che non compaiono nella descrizione."""
    text = description.lower()
    return [k for k in key_capabilities if k in tool_names and k.lower() not in text]


def is_control_flow(task):
    return bool(CONTROL_FLOW.search(task))


def verify(description, store, key, log):
    """Usa i componenti di NL2ProcessOps (estrazione task + retrieval) sulla descrizione riscritta.
    Restituisce i conteggi per zona e, per ogni task, il miglior tool con zona."""
    print(colored("\n=== VERIFICA con NL2ProcessOps (task + tool retrieval) ===", "cyan", attrs=["bold"]))
    out = MermaidLLM(LLM_MODEL, key).get_chain().invoke({"input": description})
    tasks = TaskRetrieverLLM(LLM_MODEL, key).get_chain().invoke({"input": description, "tasks": out["tasks"]})
    try:
        task_list = json.loads(tasks)
    except json.JSONDecodeError:
        task_list = ast.literal_eval(tasks)

    log.add("## Verifica (task estratti da NL2ProcessOps e tool retrieval)", "",
            "```mermaid", str(out["model"]), "```", "",
            "| Task | Tool piu' vicino | Distanza | Zona | Altri candidati |", "|---|---|---|---|---|")
    counts = {"SICURO": 0, "INCERTO": 0, "NESSUN TOOL": 0, "CONTROLLO": 0}
    rows = []
    for task in task_list:
        res = store.db.similarity_search_with_score(task, k=TOP_K)
        best_name, best_d = res[0][0].page_content.split(" ")[0], res[0][1]
        z = "CONTROLLO" if is_control_flow(task) else zone(best_d)
        counts[z] += 1
        others = ", ".join(f"{d.page_content.split(' ')[0]} ({s:.2f})" for d, s in res[1:])
        print(f"   {task}")
        print("      -> " + colored(f"{best_name} ({best_d:.3f}) {z}", ZONE_COLOR[z]) + f"   altri: {others}")
        log.add(f"| {task} | `{best_name}` | {best_d:.3f} | {z} | {others} |")
        rows.append({"task": task, "tool": best_name, "distance": best_d, "zone": z})
    summary = ", ".join(f"{k}: {v}" for k, v in counts.items())
    print(colored(f"\n   Riepilogo: {summary}  (CONTROLLO = controllo di flusso, non conta)", "cyan"))
    log.add("", f"**Riepilogo:** {summary} (CONTROLLO = solo controllo di flusso, non conta come azione)", "")
    return counts, rows


def confirm_uncertain(rows, log):
    """Chiede all'operatore di confermare i tool INCERTI. Restituisce l'insieme dei tool da passare a ProcessLLM."""
    selected = {r["tool"] for r in rows if r["zone"] == "SICURO"}
    uncertain = [r for r in rows if r["zone"] == "INCERTO"]
    if uncertain:
        print(colored("\nConferma dei tool INCERTI (Invio o s = si, n = no):", "green"))
        log.add("### Conferma dei tool INCERTI", "")
    for r in uncertain:
        ans = input(colored(f"  ? Per il task \"{r['task']}\" usare {r['tool']} ({r['distance']:.3f})? ",
                            "green")).strip().lower()
        ok = ans in ("", "s", "si", "sì", "y", "yes")
        if ok:
            selected.add(r["tool"])
        log.add(f"- {r['task']} -> `{r['tool']}` ({r['distance']:.3f}): {'confermato' if ok else 'rifiutato'}")
    log.add("", f"**Tool passati a ProcessLLM:** {', '.join(f'`{t}`' for t in sorted(selected))}", "")
    return selected


def tool_desc_str(cls):
    d = cls.description
    return json.dumps({
        "name": cls.__name__,
        "description": d["description"] + d["more details"],
        "input_parameters": d["input_parameters"],
        "output_parameters": d["output_parameters"],
        "actor": d["actor"],
    })


def generate_code(description, key, log, forced_classes):
    """ProcessLLM di NL2ProcessOps, con in piu' i tool confermati dalla Fase 0 (indipendenti dalla soglia 0.55)."""
    from ProcessLLM import ProcessLLM
    print(colored("\n=== GENERAZIONE DEL CODICE con NL2ProcessOps ===", "cyan", attrs=["bold"]))
    p = ProcessLLM(LLM_MODEL, key)
    original = p.tools_prompt_parser

    def tools_with_forced(task_llm_output):
        tool_list = original(task_llm_output)
        for cls in forced_classes:
            s = tool_desc_str(cls)
            if f'"name": "{cls.__name__}"' not in tool_list:
                tool_list += s + "\n"
        return tool_list

    p.tools_prompt_parser = tools_with_forced
    res = p.get_chain().invoke({"input": description})
    print(colored(str(res), "blue"))
    log.add("## Codice generato da NL2ProcessOps", "", "```python", str(res), "```", "")
    return res


# --------------------------------------------------------------------------- validazione del codice
def validate_code(path, classes_by_name, log):
    """Controlli statici (import, numero di argomenti) + esecuzione a secco. Restituisce True se tutto ok."""
    print(colored("\n=== VALIDAZIONE DEL CODICE GENERATO ===", "cyan", attrs=["bold"]))
    log.add("## Validazione del codice generato", "")
    problems = []
    with open(path) as f:
        source = f.read()
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        problems.append(f"errore di sintassi: {e}")
        tree = None

    if tree is not None:
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                imported.update(a.asname or a.name for a in node.names)
        missing_imports = set()
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "call" and isinstance(node.func.value, ast.Name)):
                name = node.func.value.id
                if name not in classes_by_name:
                    problems.append(f"riga {node.lineno}: {name}.call - tool inesistente nel catalogo")
                    continue
                if name not in imported:
                    missing_imports.add(name)
                expected = len(classes_by_name[name].description["input_parameters"])
                given = len(node.args) + len(node.keywords)
                if given != expected:
                    problems.append(f"riga {node.lineno}: {name}.call con {given} argomenti, attesi {expected} "
                                    f"({', '.join(classes_by_name[name].description['input_parameters']) or 'nessuno'})")
        for name in sorted(missing_imports):
            problems.append(f"{name} usato senza import")
        # funzioni segnaposto: funzioni ausiliarie che restituiscono solo una costante (simulano una capability)
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name != "process":
                body = [b for b in node.body if not (isinstance(b, ast.Expr) and isinstance(getattr(b, "value", None), ast.Constant))]
                if len(body) == 1 and isinstance(body[0], ast.Return) and isinstance(body[0].value, ast.Constant):
                    problems.append(f"avviso: {node.name}() e' un segnaposto che restituisce sempre "
                                    f"{body[0].value.value!r} (capability simulata, non eseguita)")

    # esecuzione a secco: time.sleep disattivato, timeout
    harness = ("import time; time.sleep = lambda *a, **k: None\n"
               "import runpy; runpy.run_path(%r, run_name='__main__')" % path)
    try:
        r = subprocess.run([sys.executable, "-c", harness], capture_output=True, text=True,
                           timeout=DRY_RUN_TIMEOUT)
        if r.returncode != 0:
            last = (r.stderr.strip().splitlines() or ["?"])[-1]
            problems.append(f"esecuzione a secco fallita: {last}")
            run_note = "fallita"
        else:
            run_note = "ok"
    except subprocess.TimeoutExpired:
        problems.append(f"esecuzione a secco oltre {DRY_RUN_TIMEOUT} s (ciclo infinito?)")
        run_note = "timeout"

    if problems:
        for pr in problems:
            print(colored(f"   - {pr}", "red"))
            log.add(f"- {pr}")
    else:
        print(colored("   Nessun problema: import, argomenti ed esecuzione a secco ok.", "green"))
        log.add("- Nessun problema: import, argomenti ed esecuzione a secco ok.")
    log.add("", f"**Esito validazione:** {'OK' if not problems else f'{len(problems)} problemi'} "
                f"(esecuzione a secco: {run_note})", "")
    return not problems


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
    classes_by_name = {cls.__name__: cls for cls in store.classes_tools}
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
        questions = analysis.get("questions", [])[:MAX_QUESTIONS]
        if analysis.get("clarity") == "clear" or not questions:
            print(colored("\nLa richiesta e' chiara rispetto alle capability disponibili.", "green"))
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
        if round_n == MAX_ROUNDS:
            print(colored("\nUltimo giro: le risposte vanno direttamente alla riscrittura.", "yellow"))

    # riscrittura + controllo di fedelta' (al massimo un secondo tentativo)
    keys = analysis.get("key_capabilities", [])
    result = rewrite(llm, catalog_json, request, dialogue, analysis)
    description = result.get("process_description", "")
    missing = fidelity_missing(description, keys, classes_by_name)
    log.add("## Controllo di fedelta' all'obiettivo", "",
            f"Capability chiave: {', '.join(f'`{k}`' for k in keys) or '-'}", "")
    if missing:
        print(colored(f"\nFedelta': mancano le capability chiave {missing} -> riscrittura ripetuta", "yellow"))
        log.add(f"- Primo tentativo: mancano {', '.join(missing)} -> riscrittura ripetuta", "",
                "Primo tentativo (scartato):", "", f"> {description}", "")
        feedback = (f"The process does not use these key capabilities, without which the goal is not achieved: "
                    f"{', '.join(missing)}. Add the corresponding steps.")
        result = rewrite(llm, catalog_json, request, dialogue, analysis, feedback)
        description = result.get("process_description", "")
        missing = fidelity_missing(description, keys, classes_by_name)
    fid_note = "OK: tutte presenti" if not missing else f"ATTENZIONE: mancano ancora {', '.join(missing)}"
    print(colored(f"\nControllo di fedelta': {fid_note}", "green" if not missing else "red"))
    log.add(f"- Esito: {fid_note}", "")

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

    counts, rows = verify(description, store, key, log)
    selected = confirm_uncertain(rows, log)
    # v2.1: anche i tool del catalogo citati per nome nella descrizione e le capability chiave
    # vanno a ProcessLLM (altrimenti l'LLM li usa senza import e senza conoscerne la firma)
    mentioned = {n for n in classes_by_name if re.search(r"\b" + re.escape(n) + r"\b", description)}
    extra = (mentioned | {k for k in keys if k in classes_by_name}) - selected
    if extra:
        selected |= extra
        print(colored(f"Tool aggiunti perche' citati nella descrizione / chiave: {', '.join(sorted(extra))}", "cyan"))
        log.add(f"**Tool aggiunti (citati nella descrizione o chiave):** {', '.join(f'`{t}`' for t in sorted(extra))}", "")

    if input(colored("\nGenerare il codice con NL2ProcessOps? (s/n) ", "green")).strip().lower() == "s":
        forced = [classes_by_name[t] for t in sorted(selected) if t in classes_by_name]
        generate_code(description, key, log, forced)
        if os.path.exists("llm_process_code.py"):
            os.makedirs(RUNS_DIR, exist_ok=True)
            code_copy = os.path.join(RUNS_DIR, f"codice_{log.stamp}.py")
            shutil.copy("llm_process_code.py", code_copy)
            print(colored(f"Codice copiato in {code_copy}", "green"))
            log.add(f"Codice salvato in `{code_copy}`", "")
            validate_code(code_copy, classes_by_name, log)

    path = log.save()
    print(colored(f"\nSessione salvata in {path}", "green"))


if __name__ == "__main__":
    main()
