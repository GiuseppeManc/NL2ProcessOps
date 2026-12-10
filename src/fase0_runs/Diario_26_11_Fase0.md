# Diario 26 novembre 2026 - prime sessioni reali della Fase 0

Modello: OpenAI gpt-4o-mini. Embedding locali FastEmbed bge-small. Catalogo: 84 tool (62 fabbrica + 22 droni).
Zone della Fase 0: SICURO < 0.45, INCERTO < 0.65, NESSUN TOOL. Soglia di ProcessLLM: 0.55.

## File di questa giornata (in questa cartella)
- 20261126_112500.md: log della sessione A ("Look into this area.")
- codice_A_area_notte.py: codice generato nella sessione A
- 20261126_113118.md: log della sessione B ("Search for a missing person in the forest north of the village.")
- codice_B_persona_giorno.py: codice generato nella sessione B

## Sessione A - "Look into this area."
Risposte dell'operatore:
- giro 1, coordinate: rettangolo (45.4620, 9.1850)-(45.4660, 9.1920), circa 500x500 m, dentro il geofence
- giro 2, pattern: Invio (default grid)
- giro 3: nessuna domanda (massimo dei giri raggiunto)

Andamento: una sola domanda per giro. Non sono mai stati chiesti numero di droni, giorno/notte, cosa fare se trova qualcosa, quando finire.
- Giro 1: FlyToWaypoint, CaptureAerialImage, DetectPerson, DetectVehicle, NotifyOperator. Default dell'area assurdo: (0, 0, 100).
- Giro 2: compare PlanCoveragePath (copertura a ogni waypoint). Miglioramento dovuto alla risposta.
- Giro 3: spariscono DetectPerson e NotifyOperator, resta RecordDetection.
- Riscrittura: CheckGeofence -> PlanCoveragePath -> TakeOff 100 m -> FlyToWaypoint per ogni waypoint -> Hover 30 minuti -> ReturnToHome -> Land.
  Mancano CaptureAerialImage e DetectPerson: il drone vola e torna SENZA GUARDARE.
  Il default "duration of coverage: 30 minutes" e' diventato "hover for 30 minutes".

Verifica (7 task): SICURO 5, INCERTO 2, NESSUN TOOL 0
| Task | Tool | Distanza | Zona |
|---|---|---|---|
| check geofence | CheckGeofence | 0.166 | SICURO |
| plan flight path | PlanCoveragePath | 0.343 | SICURO |
| take off 100 m | TakeOff | 0.487 | INCERTO |
| fly to each waypoint | FlyToWaypoint | 0.424 | SICURO |
| hover 30 minutes | Hover | 0.566 | INCERTO |
| return to home | ReturnToHome | 0.420 | SICURO |
| land | Land | 0.259 | SICURO |

Codice: Hover (0.566 > 0.55) scartato da ProcessLLM, quindi l'LLM lo simula con print + time.sleep(1800) (effetto E2/E4).
Esecuzione (verificata da Claude su una copia): crash alla prima chiamata
  CheckGeofence.call(position=position)['inside_geofence'] -> TypeError: 'bool' object is not subscriptable
  (i tool restituiscono bool; il codice li tratta come dizionari). NON eseguire: contiene sleep(1800).

## Sessione B - "Search for a missing person in the forest north of the village."
Risposta dell'operatore (giro 1, una sola risposta ricca): stesso rettangolo; giorno; 1 solo drone; uomo adulto con giacca rossa; se trovato: hover sopra, video e notifica con posizione.
Giro 2: clarity = clear, nessun'altra domanda.
Riscrittura: TakeOff 100 m -> PlanCoveragePath grid -> per ogni waypoint FlyToWaypoint, CaptureAerialImage, DetectPerson; se persona: Hover 60 s, StreamVideoToOperator 120 s, NotifyOperator con posizione; altrimenti waypoint successivo -> ReturnToHome. Processo completo e sensato.

Verifica (10 task): SICURO 4, INCERTO 5, NESSUN TOOL 1
| Task | Tool | Distanza | Zona |
|---|---|---|---|
| take off 100 m | TakeOff | 0.424 | SICURO |
| plan coverage path grid | PlanCoveragePath | 0.608 | INCERTO |
| fly to each waypoint | PlanCoveragePath (FlyToWaypoint 0.44) | 0.429 | SICURO |
| capture aerial image | CaptureAerialImage | 0.457 | INCERTO |
| detect person | DetectPerson | 0.407 | SICURO |
| hover 60 s | Hover | 0.585 | INCERTO |
| stream video 120 s | StreamVideoToOperator | 0.570 | INCERTO |
| notify operator position | NotifyOperator | 0.460 | INCERTO |
| continue to next waypoint | FlyToWaypoint | 0.663 | NESSUN TOOL (falso allarme: e' controllo di flusso) |
| return home and land | ReturnToHome | 0.441 | SICURO |

Codice: logica corretta, ma usa FlyToWaypoint, Hover e StreamVideoToOperator SENZA importarli (non superano 0.55 nel retrieval di ProcessLLM; l'LLM li conosce perche' la riscrittura scrive i nomi dei tool tra parentesi). Inoltre Hover.call() senza duration_s.
Esecuzione (verificata da Claude): NameError: name 'FlyToWaypoint' is not defined.

## Confronto con E7
| | E7 | A | B |
|---|---|---|---|
| Task | 1 | 7 | 10 |
| SICURO/INCERTO/NESSUN | 0/0/1 | 5/2/0 | 4/5/1 |
| Obiettivo raggiunto | - | no | si' |
| Codice gira | - | no (TypeError) | no (NameError) |

## Lezioni
1. La Fase 0 colma il divario di astrazione: dopo la scomposizione il retrieval funziona (distanze 0.17-0.61 contro 0.65-0.93 di E7).
2. La verifica col retrieval controlla la FATTIBILITA', non la FEDELTA' all'obiettivo (A: tutto trovato, ma niente percezione).
3. La qualita' dipende da quante informazioni da' l'operatore: serve una checklist di missione (area, target, giorno/notte, n. droni, azione al ritrovamento, fine) e domande anche all'ultimo giro.
4. Soglie non allineate: INCERTO per la Fase 0 (< 0.65) ma scartato da ProcessLLM (>= 0.55) -> tool simulati o non importati.
5. Il codice generato da NL2ProcessOps "sembra" giusto ma non gira (import mancanti, firme sbagliate, ritorni trattati come dizionari): serve un validatore (controllo statico + esecuzione a secco con timeout). Il paper valuta il codice ma non lo esegue.

## Da fare venerdi 27 (rifinitura)
1. Checklist di missione nel prompt di analisi + domande anche all'ultimo giro.
2. Riscrittura fedele: conservare percezione/rilevamento; i default non diventano azioni.
3. Controllo di fedelta': capability chiave dell'analisi presenti nel processo finale.
4. Validatore del codice generato (X.call importato, esecuzione a secco con timeout).
5. Tool INCERTI: conferma dell'operatore o passati direttamente a ProcessLLM; filtrare i task di solo controllo di flusso.
6. Rilanciare A e B con le stesse risposte + una richiesta gia' precisa di controllo -> tabella prima/dopo.
7. Bozza idea sciami: SplitAreaIntoSectors + un sotto-processo per settore/drone (da note Q4).
