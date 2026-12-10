# Prove della Fase 0 v3 (per l'incontro del 7/12)

Formato: una regola per riga, `parole|chiave => risposta`. A ogni domanda si usa la prima regola non ancora usata le cui parole compaiono nella domanda (`*` = qualsiasi domanda). Senza regola adatta la domanda si chiede da tastiera.

| Prova | Comando (da src/) |
|---|---|
| A - esempio dei professori | `python fase0_v3.py "Explore this area." --risposte prove_v3/A_esplora_veicoli.txt` |
| B - persona scomparsa, notte | `python fase0_v3.py "Search for a missing person in this area." --risposte prove_v3/B_persona_notte.txt` |
| C - richiesta gia' chiara | `python fase0_v3.py "Take off, explore the whole selected area with a grid pattern in daylight, detect vehicles with the RGB camera, record the geographic position of every detected vehicle and return to base."` |
| D - non soddisfabile | `python fase0_v3.py "Explore this area and deliver a first-aid kit to any person found." --risposte prove_v3/D_consegna.txt` |
