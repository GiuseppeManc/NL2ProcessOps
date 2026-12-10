"""
capability_catalog.py - Catalogo v2 dei tool (incontro del 30/11/2026).

Carica catalogo_v2.json, lo verifica contro le classi reali in tools/ e offre
le funzioni che usera' la Fase 0 v3:

  - capabilities_for_prompt()      testo delle capability da dare all'LLM
  - analyse_selection(caps, known) dato un insieme di capability:
        * tool necessari (con chiusura automatica: chi produce gli input,
          chi stabilisce le precondizioni di stato)
        * input utente obbligatori mancanti        -> DOMANDE
        * input utente opzionali con default       -> conferme / domande opzionali
        * precondizioni d'ambiente sconosciute     -> DOMANDE
        * scelte ambigue tra piu' tool produttori  -> DOMANDE con opzioni
  - unknown_capabilities(ids)      capability richieste ma non presenti nel catalogo

Uso da riga di comando (da dentro src/):
  python capability_catalog.py                      # verifica il catalogo
  python capability_catalog.py --demo vehicle_detection area_exploration object_geolocation
"""
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG_PATH = os.path.join(HERE, "catalogo_v2.json")
TOOLS_DIR = os.path.join(HERE, "tools")


def load_catalog(path=CATALOG_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_tool_classes():
    """Stesso caricamento di ToolsManagerDB.ToolStore, senza embedding."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    classes = {}
    for file in sorted(os.listdir(TOOLS_DIR)):
        if file.endswith(".py") and file != "__init__.py":
            module = importlib.import_module(f"tools.{file[:-3]}")
            for name in dir(module):
                obj = getattr(module, name)
                if isinstance(obj, type) and hasattr(obj, "description"):
                    classes[name] = obj
    return classes


# --------------------------------------------------------------------------- verifica
def validate(catalog, classes):
    errors, warnings = [], []
    caps = {c["id"]: c for c in catalog["capabilities"]}
    tools = catalog["tools"]
    cats = catalog["capability_categories"]

    for r in catalog.get("purpose_rules", []):
        if r["when"] not in caps or r["needs_category"] not in cats \
                or any(o not in caps for o in r.get("options", [])):
            errors.append(f"purpose_rule {r}: capability o categoria inesistente")
    for cid, c in caps.items():
        if c["category"] not in cats:
            errors.append(f"capability {cid}: categoria '{c['category']}' sconosciuta")
        for sg in c.get("suggests", []):
            if sg not in caps:
                errors.append(f"capability {cid}: suggerisce {sg}, che non esiste")
        for t in c["tools"]:
            if t not in tools:
                errors.append(f"capability {cid}: tool {t} non descritto nel catalogo")

    for tname, t in tools.items():
        if tname not in classes:
            errors.append(f"{tname}: nel catalogo ma non esiste in tools/")
            continue
        d = classes[tname].description
        if t["capability"] not in caps:
            errors.append(f"{tname}: capability '{t['capability']}' inesistente")
        elif tname not in caps[t["capability"]]["tools"]:
            warnings.append(f"{tname}: non elencato nella sua capability {t['capability']}")
        ins = [f"{i['name']}:{i['type']}" for i in t["inputs"]]
        if ins != d["input_parameters"]:
            errors.append(f"{tname}: input {ins} diversi dalla classe {d['input_parameters']}")
        outs = [f"{o['name']}:{o['type']}" for o in t["outputs"]]
        if outs != d["output_parameters"]:
            errors.append(f"{tname}: output {outs} diversi dalla classe {d['output_parameters']}")
        for i in t["inputs"]:
            if i["source"] not in ("user", "tool", "derived"):
                errors.append(f"{tname}.{i['name']}: source '{i['source']}' sconosciuta")
            if i["source"] == "tool":
                for p in i.get("produced_by", []):
                    if p not in tools:
                        errors.append(f"{tname}.{i['name']}: produttore {p} inesistente")
                    elif not any(o["type"] == i["type"] or (i.get("item_of_list") and o["type"] == "list")
                                 for o in tools[p]["outputs"]):
                        errors.append(f"{tname}.{i['name']}: {p} non produce un {i['type']}")
            if not i["required"] and "default" not in i:
                warnings.append(f"{tname}.{i['name']}: opzionale senza default")
        for pre in t["preconditions"]:
            if pre["type"] == "state":
                for e in pre["established_by"]:
                    if e not in tools or pre["id"] not in tools[e]["effects"]:
                        errors.append(f"{tname}: precondizione {pre['id']} non stabilita da {e}")

    for cname in classes:
        if cname not in tools and classes[cname].description.get("actor") in (
                "navigation", "perception", "mapping", "energy", "comms", "safety"):
            warnings.append(f"{cname}: tool dei droni non descritto nel catalogo v2")
    return errors, warnings


# --------------------------------------------------------------------------- uso per la Fase 0
def capabilities_for_prompt(catalog):
    lines = []
    for cat, desc in catalog["capability_categories"].items():
        lines.append(f"[{cat}] {desc}")
        for c in catalog["capabilities"]:
            if c["category"] == cat:
                lines.append(f"  - {c['id']}: {c['description']} (tools: {', '.join(c['tools'])})")
    return "\n".join(lines)


def choice_points(catalog):
    """Input obbligatori che piu' tool possono produrre (senza alternativa dall'utente): possibili scelte."""
    pts = []
    for tname, t in catalog["tools"].items():
        for i in t["inputs"]:
            if i["source"] == "tool" and i["required"] and len(i.get("produced_by", [])) > 1 \
                    and i.get("alternative_source") != "user":
                pts.append({"key": f"choice:{tname}.{i['name']}", "options": i["produced_by"]})
    return pts


def purpose_gaps(catalog, capability_ids):
    """Regole di scopo: capability richieste che da sole non danno un risultato."""
    caps = {c["id"]: c for c in catalog["capabilities"]}
    gaps = []
    for r in catalog.get("purpose_rules", []):
        if r["when"] in capability_ids:
            ok = any(caps[c]["category"] == r["needs_category"] for c in capability_ids if c in caps) \
                or any(c in capability_ids for c in r.get("or_capabilities", []))
            if not ok:
                opts = r.get("options") or ([c["id"] for c in catalog["capabilities"]
                                             if c["category"] == r["needs_category"]] + r.get("or_capabilities", []))
                gaps.append({"category": r["needs_category"], "why": r["why"], "options": opts})
    return gaps


def unknown_capabilities(catalog, ids):
    known = {c["id"] for c in catalog["capabilities"]}
    return [i for i in ids if i not in known]


def analyse_selection(catalog, capability_ids, known=None):
    """known: dict con le informazioni gia' note, chiavi 'Tool.input' oppure
    'input' (vale per tutti i tool) oppure id di precondizione d'ambiente
    (es. {'area': 'whole', 'daylight': True}). Una scelta ambigua gia' risolta
    si indica con 'choice:Tool.input' -> nome del tool produttore."""
    known = known or {}
    tools = catalog["tools"]
    caps = {c["id"]: c for c in catalog["capabilities"]}

    selected, reasons = [], {}
    def add(t, why):
        if t not in selected:
            selected.append(t)
            reasons[t] = why

    for cid in capability_ids:
        for t in caps[cid]["tools"]:
            add(t, f"capability {cid}")

    ambiguous = []
    changed = True
    while changed:                       # chiusura: produttori e precondizioni di stato
        changed = False
        for t in list(selected):
            spec = tools[t]
            for i in spec["inputs"]:
                if i["source"] != "tool" or not i["required"]:
                    continue
                prods = i.get("produced_by", [])
                if any(p in selected for p in prods):
                    continue
                key = f"choice:{t}.{i['name']}"
                if key in known:
                    add(known[key], f"scelto dall'utente per {t}.{i['name']}"); changed = True
                elif len(prods) == 1:
                    add(prods[0], f"produce {i['name']} per {t}"); changed = True
                elif i.get("alternative_source") == "user":
                    pass                 # gestito sotto come input utente
                elif not any(a["key"] == key for a in ambiguous):
                    ambiguous.append({"key": key, "tool": t, "input": i["name"], "options": prods})
            for pre in spec["preconditions"]:
                if pre["type"] == "state" and not any(e in selected for e in pre["established_by"]):
                    add(pre["established_by"][0], f"stabilisce '{pre['id']}' per {t}"); changed = True
        ambiguous = [a for a in ambiguous
                     if not any(p in selected for p in a["options"]) and a["key"] not in known]

    missing_required, optional_defaults, environment = [], [], []
    for t in selected:
        spec = tools[t]
        for i in spec["inputs"]:
            from_user = i["source"] == "user" or (
                i.get("alternative_source") == "user"
                and not any(p in selected for p in i.get("produced_by", [])))
            if not from_user:
                continue
            if f"{t}.{i['name']}" in known or i["name"] in known:
                continue
            item = {"tool": t, "input": i["name"], "type": i["type"],
                    "description": i.get("description", "")}
            if "allowed_values" in i:
                item["allowed_values"] = i["allowed_values"]
            if i["required"] and "default" not in i:
                missing_required.append(item)
            else:
                item["default"] = i.get("default")
                optional_defaults.append(item)
        for pre in spec["preconditions"]:
            if pre["type"] == "environment" and pre["id"] not in known \
                    and not any(e["id"] == pre["id"] for e in environment):
                environment.append({"id": pre["id"], "description": pre["description"], "needed_by": t})

    return {"tools": selected, "reasons": reasons,
            "missing_required_inputs": missing_required,
            "optional_inputs_with_default": optional_defaults,
            "unknown_environment": environment,
            "ambiguous_choices": ambiguous}


# --------------------------------------------------------------------------- CLI
def main():
    catalog = load_catalog()
    classes = load_tool_classes()
    errors, warnings = validate(catalog, classes)
    print(f"Catalogo v2: {len(catalog['capabilities'])} capability, {len(catalog['tools'])} tool "
          f"| classi trovate in tools/: {len(classes)}")
    for w in warnings:
        print("  AVVISO:", w)
    for e in errors:
        print("  ERRORE:", e)
    print("Verifica:", "OK" if not errors else f"{len(errors)} errori")

    if "--demo" in sys.argv:
        ids = sys.argv[sys.argv.index("--demo") + 1:]
        unk = unknown_capabilities(catalog, ids)
        if unk:
            print("\nCapability NON presenti nel catalogo (richiesta non soddisfabile):", unk)
            ids = [i for i in ids if i not in unk]
        r = analyse_selection(catalog, ids)
        print("\nCapability scelte:", ids)
        print("\nTool necessari (con il motivo):")
        for t in r["tools"]:
            print(f"  - {t:28s} <- {r['reasons'][t]}")
        print("\nDOMANDE: input obbligatori che solo l'utente puo' dare:")
        for m in r["missing_required_inputs"] or [{"tool": "-", "input": "nessuno", "description": ""}]:
            print(f"  - {m['tool']}.{m['input']}: {m['description']}")
        print("\nDOMANDE: precondizioni d'ambiente sconosciute:")
        for e in r["unknown_environment"] or [{"id": "nessuna", "description": "", "needed_by": "-"}]:
            print(f"  - {e['id']} ({e['needed_by']}): {e['description']}")
        print("\nDOMANDE: scelte ambigue (piu' tool possono produrre lo stesso input):")
        for a in r["ambiguous_choices"] or [{"tool": "-", "input": "nessuna", "options": []}]:
            print(f"  - {a['tool']}.{a['input']}: {a['options']}")
        print("\nOpzionali (default, eventualmente da confermare):")
        for o in r["optional_inputs_with_default"]:
            print(f"  - {o['tool']}.{o['input']} = {o['default']}  ({o['description']})")


if __name__ == "__main__":
    main()
