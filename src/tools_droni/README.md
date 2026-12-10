# Catalogo delle capability dei droni (prima bozza, 19 novembre 2026)

Tool dei droni per NL2ProcessOps, scritti nello stesso formato di `src/tools/camera.py`.
Ogni file è un "agente" della chat del professore (Drone AI Agents Examples) e ogni classe è un'operazione.

**Questa cartella NON viene caricata dalla pipeline**: `ToolsManagerDB.py` legge solo `src/tools/`.
Così l'esperimento E6 (richieste sui droni con i soli tool di fabbrica) resta pulito.

## Come attivarli (esperimento E7)

Da dentro `src/`:

```bash
cp tools_droni/*.py tools/
```

Per tornare alla situazione originale basta togliere da `tools/` i sei file
`navigation.py`, `perception.py`, `mapping.py`, `energy.py`, `comms.py`, `safety.py`
(spostandoli, ad esempio, in una cartella `tools_disattivati/`).

## Contenuto: 6 agenti, 22 operazioni

| File (actor) | Dominio della chat | Operazioni |
|---|---|---|
| `navigation.py` | Act / Plan | TakeOff, Land, FlyToWaypoint, Hover, ReturnToHome, PlanCoveragePath |
| `perception.py` | Sense / Understand | CaptureAerialImage, CaptureThermalImage, DetectPerson, DetectVehicle, TrackTarget |
| `mapping.py` | Understand / Plan | GetCurrentPosition, RecordDetection, SplitAreaIntoSectors, ComputeCoverage |
| `energy.py` | Assure | GetBatteryLevel, EstimateRemainingFlightTime |
| `comms.py` | Collaborate | NotifyOperator, StreamVideoToOperator, ShareDetectionWithSwarm |
| `safety.py` | Assure | CheckGeofence, EmergencyLanding |

`flotta_esempio.json` descrive una flotta di 5 droni con 3 profili (scout termico, tracker, relay):
serve più avanti per la Fase finale (sciami), la pipeline oggi non lo usa.

## Convenzioni

- **Posizione**: tupla `(latitudine, longitudine, altitudine_m)`.
- **Area**: lista di punti `(latitudine, longitudine)` che formano un poligono.
- **Immagini**: `np.matrix`, come nei tool originali.
- Le descrizioni sono in inglese perché i prompt e i task della pipeline sono in inglese:
  il retrieval confronta il testo del task con `NomeClasse + nomefile + description`.
  Il campo `more details` non entra nell'embedding ma viene passato all'LLM che genera il codice.
- I metodi `call()` sono finti: restituiscono valori fissi o casuali (es. `DetectPerson`
  trova una persona nel 20% dei casi), così lo script generato si può eseguire.
- Nessun file importa classi a livello di modulo: `ToolStore` tratta come tool **ogni** classe
  che trova nel file.

## Limiti voluti di questa prima versione (da discutere)

- **Nessun identificativo del drone** nei parametri: il campo `actor` indica il tipo di agente,
  non il drone specifico. È lo stesso limite di NL2ProcessOps per gli sciami (punto 2 del professore).
- `SplitAreaIntoSectors` e `ShareDetectionWithSwarm` esistono già per preparare il caso multi-drone,
  ma la pipeline attuale genera comunque un processo per un solo esecutore.
- Granularità: alcune operazioni potrebbero essere spezzate (es. `PlanCoveragePath`) o unite
  (es. `CaptureThermalImage` + `DetectPerson`). Il retrieval sugli esperimenti E6/E7 dirà cosa funziona meglio.

## Aggiornamento 1 dicembre 2026 - catalogo v2

- Aggiunti 2 tool (ora **24**): `DetectObstacle` (perception.py) e `GeolocateDetection` (mapping.py),
  per coprire l'esempio "Explore this area" della mail del 30/11. Copiati anche in `src/tools/`.
- La rappresentazione esplicita dei tool (capability, input obbligatori/opzionali e loro origine,
  output, precondizioni, effetti) e' in **`src/catalogo_v2.json`**; il caricamento, la verifica
  e l'analisi "quali informazioni mancano" sono in **`src/capability_catalog.py`**.
  Le classi Python non sono state toccate: la pipeline NL2ProcessOps originale non cambia.
