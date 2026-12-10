"""
fase0_v3.py - FASE 0 v3: costruzione dinamica della richiesta guidata dal catalogo (2 dicembre 2026).

Risponde alla mail dei professori del 30/11: le domande non vengono da una checklist fissa (v2.1)
ma dalle CAPABILITY e dai TOOL del catalogo (catalogo_v2.json). Schema: Incontro_07_12/Architettura_sistema.pdf

Ciclo (a ogni risposta dell'operatore si riparte dal passo 1):
  1. ESTRAZIONE CAPABILITY (LLM, P1)  capability richieste, alternative da scegliere, capability opzionali,
                                      parti fuori catalogo, fatti gia' noti (slot), scelte gia' fatte.
  2. SODDISFABILE? (codice)           le parti fuori catalogo vanno al passo 6-7.
  3. ANALISI INFORMAZIONI (codice)    capability_catalog.analyse_selection: chiusura dei tool,
                                      input utente obbligatori mancanti, precondizioni d'ambiente, scelte ambigue.
  4. DOMANDE (LLM, P2)                una domanda mirata per lacuna; nessuna lacuna -> passo 5.
  6-7. CAPABILITY MANCANTI (LLM, P3)  quale tool servirebbe, cosa andrebbe configurato; proposta all'operatore.
  5. RISCRITTURA + FEDELTA' (LLM, P4) richiesta raffinata + descrizione del processo; tutti i tool scelti presenti.
Poi: NL2ProcessOps genera il codice con i tool scelti al passo 3 (non piu' decisi dalla soglia del retrieval),
validatore (da v2.1) e controllo di fedelta' sul codice (i tool scelti vengono chiamati davvero?).

Uso, da dentro src/:
    python fase0_v3.py "Explore this area."
    python fase0_v3.py "Explore this area." --risposte prove_v3/esplora_veicoli.txt
File delle risposte: righe "parole|chiave => risposta" (vedi prove_v3/LEGGIMI.md); le domande senza
regola adatta vengono chieste da tastiera.
v3.1 (2/12 pomeriggio): P1 spezza la richiesta in parti (parte senza capability = fuori catalogo),
regole di scopo dal catalogo, scelte possibili passate da subito, protezioni sui "decide default",
correzione automatica del codice dopo il validatore.
v3.3 (2/12): fatti e scelte accettati solo con le parole dell'operatore che li giustificano (evidence),
opzioni della regola di scopo dal catalogo, rimozione degli import inutili.
v3.4 (2/12): capability suggerite dal catalogo (suggests) chieste sempre come si'/no; controllo di
sicurezza sul codice (ogni uscita dopo il decollo passa da ReturnToHome/Land): il rientro mancante viene
inserito dal codice (correzione deterministica); l'LLM corregge solo gli errori del validatore.
v3.5 (5/12): ramo non soddisfabile con scelta esplicita 1/2 (risposta ambigua richiesta); le parti
a cui l'operatore rinuncia sono tolte dal codice; se serve un tool nuovo, il programma dice cosa aggiungere.
v3.6 (5/12): capability acquisite stabili tra i giri (escono solo se rifiutate); niente domanda tecnica
doppia quando una scelta coincide con una domanda si'/no; opzioni descritte senza nomi di tool;
correzione deterministica dei tipi di ritorno dal catalogo (l'LLM correttore resta come ultima risorsa).
"""
import datetime
import json
import os
import re
import shutil
import sys

from termcolor import colored

import capability_catalog as cc
from fase0 import dialogue_text, generate_code, parse_json, validate_code
from llm_config import LLM_MODEL, PROVIDER, get_api_key, get_llm

# --------------------------------------------------------------------------- impostazioni
MAX_ROUNDS = 4          # giri di domande al massimo
MAX_QUESTIONS = 3       # domande per giro
MAX_REPAIRS = 2         # tentativi di correzione automatica del codice
RUNS_DIR = "fase0_runs"
SHARED_SLOTS = {"area"}  # input con lo stesso significato in piu' tool: slot unico
DECIDE = "decide default"

# --------------------------------------------------------------------------- prompt
P1_EXTRACT = """You are the CAPABILITY EXTRACTOR of a system that turns an operator's request into an executable
process for drones. You do not see individual tools: you see the CAPABILITIES the system offers.

You receive:
- CAPABILITIES: the catalog, grouped by category (id: description).
- SLOTS: the facts that only the operator can give (tool inputs and mission conditions), key: description.
- CHOICE POINTS: inputs that different tools can provide (e.g. an image from the RGB or the thermal camera).
- REQUEST and DIALOGUE (questions already asked and the operator's answers).

Work on the request AS REFINED BY THE DIALOGUE. Answer with a JSON object with exactly these keys:
{
  "goal": "one sentence: what the operator wants to obtain",
  "request_parts": [{"part": "a piece of the request, in the operator's words", "capabilities": ["ids"]}],
  "required_capabilities": ["ids"],
  "alternatives": [{"category": "...", "options": ["ids"], "why": "..."}],
  "optional_capabilities": [{"id": "...", "why": "..."}],
  "known_facts": {"slot key": {"value": "...", "evidence": "the exact words of the request or of an answer"}},
  "choices": {"choice:Tool.input": {"tool": "Tool", "evidence": "the exact words of the request or of an answer"}}
}

How to fill it:
1. request_parts: split the request (and what the operator added in the dialogue) into its parts, one per
   action or result asked. For each part list the capability ids that perform it. If NO capability can
   perform a part, give it "capabilities": [] - never force a capability that does not really do it.
   If the operator agreed in the dialogue to proceed without a part, do not list that part.
2. required_capabilities: all capabilities of the request_parts, plus those accepted in the dialogue,
   plus return_to_base when drones fly (unless the operator says otherwise). Do NOT add takeoff, landing,
   image acquisition or positioning only because another capability needs them: the system adds them.
   Use image acquisition only if the operator says which camera or says day/night.
3. alternatives: when a part implies a category but not WHICH capability of it (e.g. "explore", "look into",
   "check" an area implies detection, but of what?). Not when the dialogue has already chosen.
4. optional_capabilities: capabilities NOT asked that would naturally complete the result, e.g. the
   geographic location of each detection (object_geolocation), recording detections (detection_recording),
   notifying the operator. Only if not yet accepted or declined in the dialogue.
5. known_facts: ONLY slot keys from SLOTS, ONLY with values the request or the dialogue really give.
   "This area" is the area selected on the map, but slot "area" is known only when it is said whether the
   WHOLE area or a specific part must be covered. Write "decide default" ONLY when the operator ANSWERED a
   question saying the system can decide. Never fill a slot that nobody mentioned: "evidence" must COPY the
   operator's own words that state the fact (e.g. "in daylight", "the whole area"); no words, no fact.
6. choices: only CHOICE POINTS settled by the request or the dialogue ("at night" -> thermal camera
   for the image; "geographic position of each vehicle" -> GeolocateDetection for the position), with the
   operator's words as "evidence".

EXAMPLES (ids are the real ones):
- REQUEST "Explore this area.", no dialogue ->
  request_parts [{"part": "explore this area", "capabilities": ["area_exploration"]}],
  required ["area_exploration", "return_to_base"],
  alternatives [{"category": "detection", "options": ["person_detection", "vehicle_detection", "obstacle_detection"],
  "why": "the operator did not say what to look for"}], optional [], known_facts {} (area: whole or part not said).
- Same request, DIALOGUE "Q: What do you want to detect? A: vehicles. Q: Whole area or a region? A: the whole area." ->
  required ["area_exploration", "vehicle_detection", "return_to_base"], alternatives [],
  optional [{"id": "object_geolocation", ...}, {"id": "detection_recording", ...}], known_facts {"area": {"value": "whole area", "evidence": "the whole area"}}.
- REQUEST "Search for a missing person in this area at night." ->
  request_parts [{"part": "search this area", "capabilities": ["area_exploration"]},
  {"part": "a missing person", "capabilities": ["person_detection"]}],
  required ["area_exploration", "person_detection", "return_to_base"], known_facts {"daylight": {"value": "no, night", "evidence": "at night"}},
  choices {"choice:DetectPerson.image": {"tool": "CaptureThermalImage", "evidence": "at night"}}.
- REQUEST "Explore this area and deliver a first-aid kit to any person found." ->
  request_parts [{"part": "explore this area", "capabilities": ["area_exploration"]},
  {"part": "any person found", "capabilities": ["person_detection"]},
  {"part": "deliver a first-aid kit", "capabilities": []}].
"""

P1_CHECK = """You check whether ONE part of an operator's request can be performed with the system's CAPABILITIES.
Read every capability description carefully. A part is covered if one capability OR A COMBINATION of
capabilities performs it, e.g. "record the geographic position of every detected vehicle" =
object_geolocation + detection_recording; "look for injured people at night" = person_detection +
thermal_image_acquisition. Answer [] only if really no capability performs it.
Answer ONLY with JSON: {"capabilities": ["ids"], "reason": "one sentence"}"""

P2_QUESTIONS = """You are the QUESTION GENERATOR of a system that builds drone missions. You receive the GOAL,
the DIALOGUE so far and the GAPS: what is still missing to build the process with the available capabilities.
Each gap has an id, a kind and the catalog information about it:
- alternative: several capabilities of one category fit the goal -> ask WHICH, listing the options in plain
  words (e.g. "What do you want to detect or analyse in the area: people, vehicles or obstacles?").
- missing_input: a value only the operator knows, required by a tool -> ask for it, using its description
  (e.g. "Do you want to inspect the whole area or only a specific region?").
- environment: a condition of the mission a tool depends on (e.g. "Will the mission take place in daylight?").
- ambiguous_choice: different tools can provide the same input -> offer them as options in operator words
  (e.g. "Should the drones use the normal (RGB) camera or the thermal camera?").
- optional_capability: something that would complete the result -> yes/no question
  (e.g. "Do you want the geographic location of every detected vehicle?").

Rules:
- Every question is TARGETED at one gap (or two closely related gaps): never "please specify better".
- Never ask what the dialogue already answers. Short questions, operator language: NEVER write tool names,
  capability ids or code words (e.g. not "GeolocateDetection", say "compute the position of each vehicle").
- At most {max_q} questions, most important first, in this order of kinds: alternative, missing_input,
  environment, ambiguous_choice, optional_capability.
Answer ONLY with JSON: {{"questions": [{{"text": "...", "gaps": ["gap ids covered"]}}]}}
"""

P3_MISSING = """You are the MISSING-CAPABILITY ANALYSER of a system that builds drone missions. Part of the
operator's request cannot be done with the available CAPABILITIES. You receive the REQUEST, the DIALOGUE, the
CAPABILITIES and the OUT-OF-CATALOG parts. For each part describe the capability/tool that WOULD be needed
(name, what it does, which inputs and which configuration or hardware it would require), say what CAN still be
done with the current capabilities, and write ONE question for the operator that offers the options:
provide/configure the missing tool (and which information is needed for it) or proceed without that part.
Answer ONLY with JSON:
{
  "needed_capabilities": [{"name": "...", "description": "...", "would_need": ["inputs, configuration, hardware"]}],
  "feasible_part": "what can be done now",
  "question": "..."
}"""

P4_REWRITE = """You write the input of a process-generation system (NL2ProcessOps), which expects a WELL-DEFINED
process. You receive the operator's REQUEST, the DIALOGUE, the GOAL, the selected TOOLS with their full
specification (inputs, outputs, preconditions), the KNOWN FACTS and the DEFAULTS to use for what is not known.

Write:
- "refined_request": ONE sentence in the operator's words that states the refined request completely, e.g.
  "Explore the entire specified area, detect vehicles using the drone camera, and return the geographic location
  of every detected vehicle."
- "process_description": ONE paragraph in plain English with the steps in order, the loops (e.g. for each
  waypoint ...), the conditions (if a vehicle is detected ...) and the values. Every step is one of the
  selected tools, described in words close to its description, with the tool name in brackets, e.g.
  "the drone captures an aerial image (CaptureAerialImage)". Use EVERY selected tool, respect the
  preconditions (e.g. take off before flying), END EVERY PATH SAFELY (if the mission stops early, e.g. the
  target is found, the drone still returns to base with ReturnToHome; never leave it in the air), connect outputs to inputs (the image captured is the input of
  the detection). Defaults are VALUES of parameters, never extra actions. Do not use tools that are not selected.
- "assumptions": the defaults you used because the operator did not specify them.
Answer ONLY with JSON: {"refined_request": "...", "process_description": "...", "assumptions": ["..."]}"""


# --------------------------------------------------------------------------- utilita'
def build_slots(catalog):
    """Slot = informazioni che solo l'operatore puo' dare: input di origine user + precondizioni d'ambiente."""
    slots = {}
    for tname, t in catalog["tools"].items():
        for i in t["inputs"]:
            if i["source"] == "user" or i.get("alternative_source") == "user":
                key = i["name"] if i["name"] in SHARED_SLOTS else f"{tname}.{i['name']}"
                slots.setdefault(key, i.get("description", ""))
        for p in t["preconditions"]:
            if p["type"] == "environment":
                slots.setdefault(p["id"], p["description"])
    return slots


def known_for_catalog(facts, choices):
    """Fatti noti nel formato di analyse_selection (slot condivisi validi per tutti i tool)."""
    known = dict(facts)
    known.update(choices)
    return known


def tool_spec(catalog, classes, name):
    t = catalog["tools"][name]
    d = classes[name].description
    return {"name": name, "description": d["description"] + " " + d["more details"],
            "inputs": t["inputs"], "outputs": t["outputs"], "preconditions": t["preconditions"]}


class Log:
    def __init__(self, request):
        self.stamp = f"{datetime.datetime.now():%Y%m%d_%H%M%S}"
        self.lines = [f"# Fase 0 v3 - sessione del {datetime.datetime.now():%d/%m/%Y %H:%M}", "",
                      f"- Modello: `{LLM_MODEL}` ({PROVIDER})", "- Catalogo: `catalogo_v2.json`", "",
                      "## Richiesta dell'operatore", "", f"> {request}", ""]

    def add(self, *lines):
        self.lines.extend(lines)

    def save(self):
        os.makedirs(RUNS_DIR, exist_ok=True)
        path = os.path.join(RUNS_DIR, f"v3_{self.stamp}.md")
        with open(path, "w") as f:
            f.write("\n".join(self.lines) + "\n")
        return path


class Operator:
    """Risposte da file (per esecuzioni ripetibili) e poi da tastiera.
    Formato del file, una riga per regola:  parole|chiave => risposta
    La prima regola non ancora usata le cui parole compaiono nella domanda fornisce la risposta;
    '*' vale per qualsiasi domanda. Senza regola adatta la domanda si chiede da tastiera."""

    def __init__(self, path=None):
        self.rules = []
        if path:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=>" in line:
                        keys, ans = line.split("=>", 1)
                        self.rules.append(([k.strip().lower() for k in keys.split("|") if k.strip()], ans.strip()))

    def ask(self, question):
        print(colored(f"  ? {question}", "green"))
        ql = question.lower()
        for i, (keys, ans) in enumerate(self.rules):
            if "*" in keys or any(k in ql for k in keys):
                self.rules.pop(i)
                print(colored(f"  > {ans or '(Invio)'}   [da file]", "green"))
                return ans or "No preference: the system can decide (use the default)."
        answer = input(colored("  > ", "green")).strip()
        return answer or "No preference: the system can decide (use the default)."


REPAIR_SYSTEM = """You fix Python code generated for a drone process. The code imports tool classes and calls
Tool.call(...). IMPORTANT: a tool returns PLAIN VALUES, exactly as in its "outputs": one output -> that value
(e.g. a list, a bool, a tuple position); two or more outputs -> a Python tuple in that order
(e.g. vehicle_detected, vehicle_type = DetectVehicle.call(image)). Tools NEVER return dicts.
Keep the same logic and the same tools; fix only what the reported problems require; keep the imports
(from tools.<actor> import <Tool>) and the if __name__ == "__main__" block.
Answer ONLY with the complete corrected code inside ```python ... ```."""


def clean_imports(path):
    """Toglie le righe 'from tools.x import Y' con Y mai usato nel resto del codice."""
    lines = open(path).read().split("\n")
    body = "\n".join(l for l in lines if not l.startswith("from tools."))
    keep, removed = [], []
    for l in lines:
        m = re.match(r"from tools\.\w+ import (\w+)\s*$", l)
        if m and not re.search(r"\b" + m.group(1) + r"\b", body):
            removed.append(m.group(1))
            continue
        keep.append(l)
    if removed:
        with open(path, "w") as f:
            f.write("\n".join(keep))
    return removed


ACCESSOR = re.compile(r"""\s*(\[\s*['"](\w+)['"]\s*\]|\[\s*(\d+)\s*\]|\.get\(\s*['"](\w+)['"][^)]*\))""")


def fix_return_types(path, catalog):
    """Correzione deterministica dei tipi di ritorno: i tool restituiscono valori semplici (un output) o
    tuple (piu' output), come dice il catalogo; il generatore spesso li usa come dizionari o liste.
    Restituisce il numero di correzioni fatte."""
    code = open(path).read()
    outs = {t: [o["name"] for o in spec["outputs"]] for t, spec in catalog["tools"].items()}
    fixes = 0

    def fix_access(m, names):
        key, idx, getkey = m.group(2), m.group(3), m.group(4)
        k = key or getkey
        if len(names) == 1:
            return ""                                   # valore semplice: niente accesso
        if k is not None:
            return f"[{names.index(k)}]" if k in names else m.group(0)
        return m.group(0) if idx is not None and int(idx) < len(names) else ""

    # 1) accesso subito dopo la chiamata: Tool.call(...)['x'] / [0] / .get('x')
    out, i = [], 0
    pat = re.compile(r"\b(" + "|".join(map(re.escape, outs)) + r")\.call\(")
    while True:
        m = pat.search(code, i)
        if not m:
            out.append(code[i:]); break
        j, depth = m.end(), 1
        while j < len(code) and depth:
            depth += {"(": 1, ")": -1}.get(code[j], 0); j += 1
        out.append(code[i:j])
        a = ACCESSOR.match(code, j)
        if a:
            rep = fix_access(a, outs[m.group(1)])
            if rep != a.group(0):
                fixes += 1
            out.append(rep); j = a.end()
        i = j
    code = "".join(out)
    # 2) a, b = T.call(x)[0], T.call(x)[1]  ->  a, b = T.call(x)
    code, n = re.subn(r"=\s*((\w+)\.call\(([^\n]*?)\))\[0\],\s*\2\.call\(\3\)\[1\]", r"= \1", code)
    fixes += n
    # 3) variabili: res = T.call(...)  e poi  res['x'] / res.get('x')
    for var, tool in re.findall(r"^\s*(\w+)\s*=\s*(\w+)\.call\(", code, re.M):
        if tool not in outs:
            continue
        vpat = re.compile(r"\b" + re.escape(var) + r"""(\s*\[\s*['"](\w+)['"]\s*\]|\.get\(\s*['"](\w+)['"][^)]*\))""")
        def vrep(m, names=outs[tool], var=var):
            k = m.group(2) or m.group(3)
            if len(names) == 1:
                return var
            return f"{var}[{names.index(k)}]" if k in names else m.group(0)
        code, n = vpat.subn(vrep, code)
        fixes += n
    if fixes:
        with open(path, "w") as f:
            f.write(code)
    return fixes


TERMINAL_TOOLS = {"ReturnToHome", "Land", "EmergencyLanding"}


def check_exits(path):
    """Sicurezza: dopo il decollo ogni 'return' del processo deve essere preceduto, nello stesso blocco,
    da un rientro o un atterraggio. Fa eccezione il return dentro 'if not <esito del decollo>'."""
    import ast
    try:
        tree = ast.parse(open(path).read())
    except SyntaxError:
        return []
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "process"), None)
    if fn is None:
        return []

    def calls(node, names):
        return any(isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "call"
                   and isinstance(c.func.value, ast.Name) and c.func.value.id in names for c in ast.walk(node))

    takeoff_line, takeoff_vars = None, set()
    for n in ast.walk(fn):
        if isinstance(n, ast.Assign) and calls(n.value, {"TakeOff"}):
            takeoff_vars |= {t.id for t in n.targets if isinstance(t, ast.Name)}
            takeoff_line = n.lineno if takeoff_line is None else min(takeoff_line, n.lineno)
        elif isinstance(n, ast.Expr) and calls(n, {"TakeOff"}):
            takeoff_line = n.lineno if takeoff_line is None else min(takeoff_line, n.lineno)
    if takeoff_line is None:
        return []
    problems = []

    def visit(stmts, guarded, landed):
        for i, st in enumerate(stmts):
            done = landed or any(calls(prev, TERMINAL_TOOLS) for prev in stmts[:i])
            if isinstance(st, ast.Return) and st.lineno > takeoff_line and not guarded and not done:
                problems.append(f"riga {st.lineno}: il processo termina dopo il decollo senza ReturnToHome/Land "
                                f"(drone lasciato in volo): chiama ReturnToHome prima di questo return")
            for field in ("body", "orelse", "finalbody"):
                sub = getattr(st, field, None)
                if isinstance(sub, list) and sub and isinstance(sub[0], ast.stmt):
                    g = guarded or (isinstance(st, ast.If) and field == "body"
                                    and any(isinstance(x, ast.Name) and x.id in takeoff_vars for x in ast.walk(st.test)))
                    visit(sub, g, done)
    visit(fn.body, False, False)
    return problems


def safety_check(path, log):
    """Controllo di sicurezza + correzione deterministica: prima di ogni uscita pericolosa
    inserisce ReturnToHome.call() (stessa indentazione), poi ricontrolla."""
    probs = check_exits(path)
    if not probs:
        return True
    print(colored("Controllo di sicurezza: uscite senza rientro -> ReturnToHome aggiunto in automatico", "yellow"))
    log.add("## Controllo di sicurezza (rientro)", "", *[f"- {pr}" for pr in probs])
    lines = open(path).read().split("\n")
    for ln in sorted({int(re.match(r"riga (\d+)", pr).group(1)) for pr in probs}, reverse=True):
        indent = re.match(r"\s*", lines[ln - 1]).group(0)
        lines.insert(ln - 1, f"{indent}ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza")
    if not any(re.match(r"from tools\.\w+ import .*\bReturnToHome\b", l) for l in lines):
        lines.insert(0, "from tools.navigation import ReturnToHome")
    with open(path, "w") as f:
        f.write("\n".join(lines))
    left = check_exits(path)
    for pr in probs:
        print(colored(f"   - {pr.split(':')[0]}: corretto", "yellow"))
    log.add("", f"Correzione deterministica: ReturnToHome inserito prima di {len(probs)} uscite; "
                f"{'nessun problema residuo' if not left else 'problemi residui: ' + '; '.join(left)}", "")
    return not left


def last_problems(log):
    """Problemi dell'ultima validazione, letti dal log (validate_code li scrive come '- ...')."""
    i = max(k for k, l in enumerate(log.lines) if l.startswith("## Validazione"))
    return [l[2:] for l in log.lines[i:] if l.startswith("- ") and not l.startswith("- Nessun problema")]


def repair_code(key, code, problems, specs):
    plain = get_llm(LLM_MODEL, key, 0)
    msg = (f"PROBLEMS FOUND BY THE VALIDATOR:\n" + "\n".join(problems) +
           f"\n\nTOOLS:\n{json.dumps(specs, indent=1)}\n\nCODE:\n{code}")
    out = plain.invoke([("system", REPAIR_SYSTEM), ("human", msg)]).content
    m = re.search(r"```(?:python)?\n(.*?)```", out, re.DOTALL)
    return m.group(1) if m else out


def ask_llm(llm, system, payload):
    return parse_json(llm.invoke([("system", system), ("human", payload)]).content)


# --------------------------------------------------------------------------- passi
def _ids(items):
    """L'LLM a volte restituisce stringhe invece di oggetti: normalizza."""
    out = []
    for o in items or []:
        if isinstance(o, str):
            out.append({"id": o, "why": ""})
        elif isinstance(o, dict) and o.get("id"):
            out.append(o)
    return out


def _norm(text):
    return " ".join(re.sub(r"[^a-z0-9àèéìòù ]", " ", str(text).lower()).split())


def grounded(evidence, request, dialogue):
    """Il fatto e' accettato solo se le parole citate compaiono davvero nella richiesta o nelle risposte
    dell'operatore (non nelle domande del sistema): niente fatti inventati dal modello."""
    ev = _norm(evidence)
    if not ev:
        return False
    said = _norm(request + " " + " ".join(a for _, a in dialogue))
    if ev in said:
        return True
    words = [w for w in ev.split() if len(w) > 2]
    return bool(words) and sum(w in said.split() for w in words) / len(words) >= 0.8


def classify_missing_answer(answer):
    """1 = procedi senza la parte non fattibile, 2 = aggiungi il tool mancante, None = non chiaro."""
    a = _norm(answer)
    if re.match(r"^(1|one|uno)\b", a):
        return 1
    if re.match(r"^(2|two|due)\b", a):
        return 2
    proceed = re.search(r"\b(proceed|without|skip|continue|ignore|drop|just|senza|procedi)\b", a)
    provide = re.search(r"\b(provide|configure|add|install|attach|mount|aggiungi|configura)\b", a)
    if proceed and not provide:
        return 1
    if provide and not proceed:
        return 2
    return None


def same_part(a, b):
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    wa, wb = set(a.split()), set(b.split())
    return len(wa & wb) / max(1, min(len(wa), len(wb))) >= 0.6


def extract(llm, catalog, slots, request, dialogue, asked):
    payload = (f"CAPABILITIES:\n{cc.capabilities_for_prompt(catalog)}\n\n"
               f"SLOTS:\n{json.dumps(slots, indent=1)}\n\n"
               f"CHOICE POINTS:\n{json.dumps(cc.choice_points(catalog), indent=1)}\n\n"
               f"REQUEST:\n{request}\n\nDIALOGUE:\n{dialogue_text(dialogue)}")
    valid = {c["id"] for c in catalog["capabilities"]}
    for attempt in range(2):
        r = ask_llm(llm, P1_EXTRACT, payload)
        parts = [p for p in r.get("request_parts", []) if isinstance(p, dict)]
        req = [c for c in r.get("required_capabilities", []) if isinstance(c, str) and c in valid]
        for p in parts:
            req += [c for c in p.get("capabilities", []) if isinstance(c, str) and c in valid]
        # parti senza nessuna capability del catalogo -> fuori catalogo (deciso dal codice, non dall'LLM)
        r["out_of_catalog"] = []
        for p in parts:
            if [c for c in p.get("capabilities", []) if c in valid]:
                continue
            # doppio controllo prima di dichiarare la parte non soddisfabile
            chk = ask_llm(llm, P1_CHECK, f"CAPABILITIES:\n{cc.capabilities_for_prompt(catalog)}\n\n"
                                         f"PART OF THE REQUEST:\n{p.get('part', '')}")
            found = [c for c in chk.get("capabilities", []) if isinstance(c, str) and c in valid]
            if found:
                req += found
                print(colored(f"   (verifica: '{p.get('part', '')}' -> {', '.join(found)})", "cyan"))
            else:
                r["out_of_catalog"].append({"need": p.get("part", ""), "description": chk.get("reason", "")})
        r["required_capabilities"] = list(dict.fromkeys(req))
        if r["required_capabilities"] or r["out_of_catalog"]:
            break
        payload += ("\n\nPROBLEM WITH YOUR PREVIOUS ANSWER: you returned no capability. Split the request into "
                    "parts and map each part to the capabilities that perform it (see the examples).")
    alts = []
    for a in r.get("alternatives", []) or []:
        if isinstance(a, dict):
            opts = [o for o in a.get("options", []) if o in valid]
            if len(opts) > 1:
                alts.append({**a, "options": opts})
    r["alternatives"] = alts
    r["optional_capabilities"] = [o for o in _ids(r.get("optional_capabilities"))
                                  if o["id"] in valid and o["id"] not in r["required_capabilities"]]
    facts, rejected = {}, []
    for k, v in (r.get("known_facts") or {}).items():
        if k not in slots or v in (None, "", [], {}):
            continue
        value, evidence = (v.get("value"), v.get("evidence")) if isinstance(v, dict) else (v, "")
        was_asked = f"input:{k}" in asked or f"env:{k}" in asked
        # "decide default" vale solo se la domanda e' stata davvero fatta
        if str(value).strip().lower() == DECIDE:
            if was_asked:
                facts[k] = DECIDE
            continue
        if grounded(evidence, request, dialogue):
            facts[k] = str(value)
        else:
            rejected.append(f"{k}={value}")
    choices = {}
    for k, v in (r.get("choices") or {}).items():
        if not (isinstance(k, str) and k.startswith("choice:")):
            continue
        tool, evidence = (v.get("tool"), v.get("evidence")) if isinstance(v, dict) else (v, "")
        if tool in catalog["tools"] and (grounded(evidence, request, dialogue) or k in asked):
            choices[k] = tool
        elif tool in catalog["tools"]:
            rejected.append(f"{k}={tool}")
    if rejected:
        print(colored(f"   (scartati perche' nessuno li ha detti: {', '.join(rejected)})", "yellow"))
    r["known_facts"], r["choices"], r["rejected"] = facts, choices, rejected
    return r


POSITIVE = re.compile(r"^\s*(yes|y|sure|ok|okay|of course|please|si|sì|certo)\b", re.IGNORECASE)


def apply_answers(ext, answers):
    """Le risposte alle domande sulle capability opzionali decidono il codice, non l'LLM:
    si' -> la capability diventa richiesta; no -> esclusa per sempre."""
    for gid, ans in answers.items():
        if not gid.startswith("opt:"):
            continue
        cap = gid[4:]
        ext["optional_capabilities"] = [o for o in ext["optional_capabilities"] if o["id"] != cap]
        if POSITIVE.search(ans):
            if cap not in ext["required_capabilities"]:
                ext["required_capabilities"].append(cap)
        else:
            ext["required_capabilities"] = [c for c in ext["required_capabilities"] if c != cap]


def collect_gaps(ext, analysis, catalog, asked):
    """Lacune = alternative + input mancanti + ambiente + scelte ambigue + capability opzionali.
    Se ci sono alternative aperte si chiedono prima quelle (gli altri gap dipendono dalla scelta)."""
    caps = {c["id"]: c for c in catalog["capabilities"]}
    gaps = []
    alts = list(ext["alternatives"])
    for pg in cc.purpose_gaps(catalog, ext["required_capabilities"]):   # regole di scopo del catalogo
        if not any(a.get("category") == pg["category"] for a in alts):
            alts.append(pg)
    ext["alternatives"] = alts
    for a in alts:
        gaps.append({"id": f"alt:{a.get('category')}", "kind": "alternative", "why": a.get("why", ""),
                     "options": [{"id": o, "description": caps[o]["description"]} for o in a["options"] if o in caps]})
    for m in analysis["missing_required_inputs"]:
        key = m["input"] if m["input"] in SHARED_SLOTS else f"{m['tool']}.{m['input']}"
        gaps.append({"id": f"input:{key}", "kind": "missing_input", "needed_by": m["tool"],
                     "description": m["description"], **({"allowed_values": m["allowed_values"]} if "allowed_values" in m else {})})
    if not ext["alternatives"]:
        for e in analysis["unknown_environment"]:
            gaps.append({"id": f"env:{e['id']}", "kind": "environment", "needed_by": e["needed_by"],
                         "description": e["description"]})
        optional = {o["id"]: o.get("why", "") for o in ext["optional_capabilities"]}
        for cid in ext["required_capabilities"]:            # suggerimenti del catalogo (non dell'LLM)
            for sg in caps.get(cid, {}).get("suggests", []):
                if sg not in ext["required_capabilities"] and sg not in optional:
                    optional[sg] = f"suggested by the catalog for {cid}"
        pending_opt = {oid for oid in optional if f"opt:{oid}" not in asked}
        for a in analysis["ambiguous_choices"]:
            # se un'opzione e' gia' oggetto di una domanda si'/no (es. geolocalizzazione), la scelta
            # tecnica si risolve con quella risposta: niente domanda doppia
            if any(catalog["tools"][o]["capability"] in pending_opt for o in a["options"]):
                continue
            gaps.append({"id": a["key"], "kind": "ambiguous_choice", "input": a["input"],
                         "options": [{"description": caps[catalog["tools"][o]["capability"]]["description"]}
                                     for o in a["options"]]})
        for oid, why in optional.items():
            gaps.append({"id": f"opt:{oid}", "kind": "optional_capability",
                         "description": caps[oid]["description"], "why": why})
    # dedupe deterministico: una lacuna gia' chiesta non si richiede (l'LLM puo' non aver estratto la risposta)
    return [g for g in gaps if g["id"] not in asked]


def resolve_asked(gaps_before, asked, facts, choices):
    """Lacune gia' chieste e ancora aperte: l'operatore ha lasciato decidere al sistema."""
    for gid in asked:
        if gid.startswith("input:"):
            facts.setdefault(gid[6:], DECIDE)
        elif gid.startswith("env:"):
            facts.setdefault(gid[4:], DECIDE)


def show_round(n, ext, analysis, gaps, log):
    print(colored(f"\n=== GIRO {n} ===", "cyan", attrs=["bold"]))
    print(colored("Obiettivo: ", "cyan") + ext.get("goal", ""))
    log.add(f"## Giro {n}", "", f"**Obiettivo:** {ext.get('goal', '')}", "",
            "**1 - Capability (P1)**", "",
            f"- richieste: {', '.join(f'`{c}`' for c in ext['required_capabilities']) or '-'}")
    print(colored("1. Capability richieste: ", "cyan") + ", ".join(ext["required_capabilities"]))
    for a in ext["alternatives"]:
        print(colored(f"   Alternative ({a.get('category')}): ", "yellow") + ", ".join(a["options"]))
        log.add(f"- alternative ({a.get('category')}): {', '.join(a['options'])} - {a.get('why', '')}")
    for o in ext["optional_capabilities"]:
        print(colored(f"   Opzionale: {o['id']}", "yellow") + f" ({o.get('why', '')})")
        log.add(f"- opzionale: `{o['id']}` - {o.get('why', '')}")
    if ext["known_facts"] or ext["choices"]:
        print(colored("   Fatti noti: ", "cyan") + json.dumps({**ext["known_facts"], **ext["choices"]}, ensure_ascii=False))
        log.add(f"- fatti noti: `{json.dumps({**ext['known_facts'], **ext['choices']}, ensure_ascii=False)}`")
    print(colored("3. Tool necessari (chiusura sul catalogo):", "cyan"))
    log.add("", "**3 - Analisi informazioni (capability_catalog.py)**", "", "| Tool | Motivo |", "|---|---|")
    for t in analysis["tools"]:
        print(f"   - {t:28s} <- {analysis['reasons'][t]}")
        log.add(f"| `{t}` | {analysis['reasons'][t]} |")
    print(colored(f"   Lacune: {len(gaps)}", "cyan") + ("" if not gaps else "  " + ", ".join(g["id"] for g in gaps)))
    gap_ids = ", ".join("`" + g["id"] + "`" for g in gaps) or "nessuna"
    log.add("", f"**Lacune:** {gap_ids}", "")


# --------------------------------------------------------------------------- main
def main():
    args = sys.argv[1:]
    answers_file = None
    if "--risposte" in args:
        i = args.index("--risposte")
        answers_file = args[i + 1]
        args = args[:i] + args[i + 2:]
    key = get_api_key()
    llm = get_llm(LLM_MODEL, key, 0)
    if PROVIDER == "openai":
        llm = llm.bind(response_format={"type": "json_object"})

    catalog = cc.load_catalog()
    classes = cc.load_tool_classes()
    errors, _ = cc.validate(catalog, classes)
    if errors:
        print(colored(f"Catalogo non valido ({len(errors)} errori): python capability_catalog.py", "red"))
        return
    slots = build_slots(catalog)
    print(colored(f"Catalogo v2: {len(catalog['capabilities'])} capability, {len(catalog['tools'])} tool, "
                  f"{len(slots)} slot", "green"))

    request = " ".join(args) if args else input(colored("Richiesta dell'operatore:\n> ", "green")).strip()
    operator = Operator(answers_file)
    log = Log(request)
    dialogue, asked, facts, choices, answers = [], set(), {}, {}, {}
    given_up, missing_report, acquired = [], [], set()
    ext = analysis = None
    satisfiable = True

    for n in range(1, MAX_ROUNDS + 2):
        # 1. estrazione delle capability (ripetuta a ogni giro: l'insieme dei tool si restringe o cambia)
        ext = extract(llm, catalog, slots, request, dialogue, asked)
        apply_answers(ext, answers)
        # le capability gia' riconosciute restano acquisite da un giro all'altro (il modello non puo'
        # "dimenticarle"); escono solo se l'operatore le rifiuta
        declined = {g[4:] for g, a in answers.items() if g.startswith("opt:") and not POSITIVE.search(a)}
        acquired.update(ext["required_capabilities"])
        ext["required_capabilities"] = [c for c in list(dict.fromkeys(ext["required_capabilities"] + sorted(acquired)))
                                        if c not in declined]
        ext["optional_capabilities"] = [o for o in ext["optional_capabilities"]
                                        if o["id"] not in ext["required_capabilities"]]
        ext["out_of_catalog"] = [o for o in ext.get("out_of_catalog", [])
                                 if not any(same_part(o.get("need", ""), g) for g in given_up)]
        facts = dict(ext["known_facts"])
        choices = dict(ext["choices"])
        resolve_asked(None, asked, facts, choices)
        for cp in cc.choice_points(catalog):    # opzionale rifiutata -> la scelta va sull'altra opzione
            refused = [o for o in cp["options"] if catalog["tools"][o]["capability"] in declined]
            others = [o for o in cp["options"] if o not in refused]
            if refused and others and cp["key"] not in choices:
                choices[cp["key"]] = others[0]

        # 2. soddisfabile? -> 6-7
        if ext.get("out_of_catalog"):
            print(colored("\n2. Parti NON soddisfabili con il catalogo: ", "red") +
                  "; ".join(o.get("need", "") for o in ext["out_of_catalog"]))
            log.add(f"## Giro {n} - richiesta non soddisfabile", "", "**Fuori catalogo:**", "",
                    *[f"- {o.get('need')}: {o.get('description')}" for o in ext["out_of_catalog"]], "")
            if n > MAX_ROUNDS:
                satisfiable = False
                break
            payload = (f"REQUEST:\n{request}\n\nDIALOGUE:\n{dialogue_text(dialogue)}\n\n"
                       f"CAPABILITIES:\n{cc.capabilities_for_prompt(catalog)}\n\n"
                       f"OUT-OF-CATALOG:\n{json.dumps(ext['out_of_catalog'], indent=1)}")
            m = ask_llm(llm, P3_MISSING, payload)
            needed = m.get("needed_capabilities", [])
            print(colored("6-7. Capability che servirebbero:", "magenta"))
            log.add("**6-7 - Capability mancanti (P3)**", "")
            for c in needed:
                print(f"   - {c.get('name')}: {c.get('description')}  (servirebbe: {', '.join(c.get('would_need', []))})")
                log.add(f"- **{c.get('name')}**: {c.get('description')} - servirebbe: {', '.join(c.get('would_need', []))}")
            print(colored("   Fattibile ora: ", "magenta") + m.get("feasible_part", ""))
            log.add("", f"Fattibile ora: {m.get('feasible_part', '')}", "")
            parts = [o.get("need", "") for o in ext["out_of_catalog"]]
            # scelta esplicita a due opzioni: una risposta ambigua ("yes", "ok") viene richiesta
            q = (m.get("question", "The request contains a part the drones cannot do.") +
                 f"\n      1 = proceed without: {'; '.join(parts)}"
                 f"\n      2 = add/configure the missing tool (the process cannot be generated now)")
            choice, answer = None, ""
            for attempt in range(2):
                answer = operator.ask(q if attempt == 0 else "Please choose: 1 = proceed without that part, "
                                                              "2 = add the missing tool.")
                choice = classify_missing_answer(answer)
                if choice:
                    break
                print(colored("   (risposta non chiara: serve 1 oppure 2)", "yellow"))
            if not choice:
                choice = 1
                print(colored("   (ancora non chiara: si procede senza la parte non fattibile)", "yellow"))
            log.add(f"- **D:** {q}", f"  **R:** {answer} -> scelta {choice}", "")
            if choice == 2:
                missing_report = needed
                satisfiable = False
                break
            given_up += parts
            dialogue.append((m.get("question", ""), f"Proceed without: {'; '.join(parts)}."))
            continue

        # 3. analisi delle informazioni (deterministica, sul catalogo)
        caps = list(dict.fromkeys(ext["required_capabilities"]))
        analysis = cc.analyse_selection(catalog, caps, known_for_catalog(facts, choices))
        gaps = collect_gaps(ext, analysis, catalog, asked)
        show_round(n, ext, analysis, gaps, log)
        if not gaps:
            print(colored("\nNessuna lacuna: la richiesta e' completa rispetto al catalogo.", "green"))
            break
        if n > MAX_ROUNDS:
            print(colored("\nGiri esauriti: le lacune rimaste usano i default.", "yellow"))
            log.add("Giri esauriti: le lacune rimaste usano i default.", "")
            break

        # 4. domande mirate generate dalle lacune
        q = ask_llm(llm, P2_QUESTIONS.format(max_q=MAX_QUESTIONS),
                    f"GOAL:\n{ext.get('goal', '')}\n\nDIALOGUE:\n{dialogue_text(dialogue)}\n\n"
                    f"GAPS:\n{json.dumps(gaps, indent=1, ensure_ascii=False)}")
        questions = q.get("questions", [])[:MAX_QUESTIONS]
        if not questions:
            break
        print(colored("\n4. Domande (Invio = decidi tu):", "green"))
        log.add(f"**4 - Domande (P2)**", "")
        for item in questions:
            answer = operator.ask(item.get("text", ""))
            dialogue.append((item.get("text", ""), answer))
            asked.update(item.get("gaps", []))
            for g in item.get("gaps", []):
                answers[g] = answer
            log.add(f"- **D:** {item.get('text', '')}  _(lacune: {', '.join(item.get('gaps', []))})_",
                    f"  **R:** {answer}")
        log.add("")

    if not satisfiable:
        print(colored("\nRichiesta non soddisfabile con il catalogo attuale: processo non generato.", "red"))
        log.add("**Esito:** richiesta non soddisfabile con il catalogo attuale, processo non generato.", "")
        if missing_report:
            print(colored("Per renderla fattibile bisogna aggiungere al catalogo (catalogo_v2.json + classe in tools/):", "red"))
            log.add("", "**Da aggiungere al catalogo per renderla fattibile:**", "")
            for c in missing_report:
                print(f"   - {c.get('name')}: {c.get('description')}")
                print(f"     informazioni/configurazione: {', '.join(c.get('would_need', []))}")
                log.add(f"- {c.get('name')}: {c.get('description')} - informazioni/configurazione: "
                        f"{', '.join(c.get('would_need', []))}")
            print("   Poi rilanciare la richiesta.")
        print(colored(f"Sessione salvata in {log.save()}", "green"))
        return

    # 5. riscrittura + fedelta'
    tools = analysis["tools"]
    defaults = [f"{o['tool']}.{o['input']} = {o['default']}" for o in analysis["optional_inputs_with_default"]]
    defaults += [f"{k}: choose a reasonable default" for k, v in facts.items() if v == DECIDE]
    payload = (f"REQUEST:\n{request}\n\nDIALOGUE:\n{dialogue_text(dialogue)}\n\nGOAL:\n{ext.get('goal', '')}\n\n"
               f"TOOLS:\n{json.dumps([tool_spec(catalog, classes, t) for t in tools], indent=1)}\n\n"
               f"KNOWN FACTS:\n{json.dumps({**facts, **choices}, indent=1)}\n\nDEFAULTS:\n" + "\n".join(defaults))
    res = ask_llm(llm, P4_REWRITE, payload)
    missing = [t for t in tools if not re.search(r"\b" + t + r"\b", res.get("process_description", ""))]
    if missing:
        print(colored(f"\nFedelta': mancano {missing} -> riscrittura ripetuta", "yellow"))
        log.add(f"Fedelta': primo tentativo senza {', '.join(missing)} -> riscrittura ripetuta", "")
        res = ask_llm(llm, P4_REWRITE, payload + f"\n\nPROBLEM WITH YOUR PREVIOUS ANSWER - FIX IT:\n"
                      f"these selected tools are missing from the process: {', '.join(missing)}.")
        missing = [t for t in tools if not re.search(r"\b" + t + r"\b", res.get("process_description", ""))]
    description = res.get("process_description", "")
    print(colored("\n=== 5. RICHIESTA RAFFINATA ===", "cyan", attrs=["bold"]))
    print(res.get("refined_request", ""))
    print(colored("\nProcesso (input per NL2ProcessOps):", "cyan"))
    print(description)
    fid = "OK: tutti i tool scelti sono presenti" if not missing else f"mancano ancora {', '.join(missing)}"
    print(colored(f"Fedelta': {fid}", "green" if not missing else "red"))
    log.add("## 5 - Richiesta raffinata (P4)", "", f"> {res.get('refined_request', '')}", "",
            "**Descrizione del processo (input per NL2ProcessOps):**", "", description, "",
            f"**Fedelta':** {fid}", "", "**Assunzioni:**", "", *[f"- {a}" for a in res.get("assumptions", [])], "")

    if input(colored("\nGenerare il codice con NL2ProcessOps? (s/n) ", "green")).strip().lower() == "s":
        generate_code(description, key, log, [classes[t] for t in tools])
        if os.path.exists("llm_process_code.py"):
            os.makedirs(RUNS_DIR, exist_ok=True)
            code_copy = os.path.join(RUNS_DIR, f"codice_v3_{log.stamp}.py")
            shutil.copy("llm_process_code.py", code_copy)
            removed = clean_imports(code_copy)
            if removed:
                print(colored(f"Import inutili rimossi: {', '.join(removed)}", "cyan"))
                log.add(f"Import inutili rimossi: {', '.join(removed)}", "")
            log.add(f"Codice salvato in `{code_copy}`", "")
            safety_check(code_copy, log)
            nfix = fix_return_types(code_copy, catalog)
            if nfix:
                print(colored(f"Tipi di ritorno corretti in automatico dal catalogo: {nfix} punti", "yellow"))
                log.add(f"Correzione deterministica dei tipi di ritorno (dal catalogo): {nfix} punti", "")
            ok = validate_code(code_copy, classes, log)
            for attempt in range(1, MAX_REPAIRS + 1):
                if ok:
                    break
                problems = last_problems(log)
                print(colored(f"\nCorrezione automatica del codice ({attempt}/{MAX_REPAIRS})", "yellow"))
                log.add(f"## Correzione automatica {attempt}", "", *[f"- {p}" for p in problems], "")
                fixed = repair_code(key, open(code_copy).read(), problems,
                                    [tool_spec(catalog, classes, t) for t in tools])
                code_copy = os.path.join(RUNS_DIR, f"codice_v3_{log.stamp}_fix{attempt}.py")
                with open(code_copy, "w") as f:
                    f.write(fixed)
                clean_imports(code_copy)
                log.add(f"Codice corretto salvato in `{code_copy}`", "")
                safety_check(code_copy, log)
                fix_return_types(code_copy, catalog)
                ok = validate_code(code_copy, classes, log)
            # fedelta' sul codice: i tool scelti al passo 3 vengono chiamati davvero?
            src = open(code_copy).read()
            called = set(re.findall(r"\b(\w+)\.call\(", src))
            not_called = [t for t in tools if t not in called]
            extra = sorted(called - set(tools))
            print(colored("Fedelta' del codice: ", "cyan") +
                  ("tutti i tool scelti sono chiamati" if not not_called else f"NON chiamati: {', '.join(not_called)}") +
                  (f" | chiamati ma non scelti: {', '.join(extra)}" if extra else ""))
            log.add("## Fedelta' del codice", "",
                    f"- tool scelti non chiamati: {', '.join(not_called) or 'nessuno'}",
                    f"- tool chiamati ma non scelti al passo 3: {', '.join(extra) or 'nessuno'}", "")

    print(colored(f"\nSessione salvata in {log.save()}", "green"))


if __name__ == "__main__":
    main()
