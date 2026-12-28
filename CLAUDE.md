# Istruzioni per lo sviluppo

Progetto d'esame: confronto tra PostgreSQL, PyLucene e Whoosh su giochi Steam. Stato e comandi sono nel `README.md`.

## Requisiti della traccia da rispettare
- 3 motori, ognuno con almeno 2 modelli di ranking; query generiche e su campi.
- 10 UIN, almeno 3 sui campi, ognuna con una caratteristica particolare.
- Misure calcolate per ogni query e ogni configurazione; tabelle e grafici.

## Regole
- Codice in inglese; commenti, docstring, README e commit in italiano.
- Ogni motore implementa `SearchEngine` in `steamsearch/engines/base.py`. CLI, benchmark e web usano solo quell'interfaccia.
- Le scelte che influenzano il confronto devono essere uguali nei tre motori: ricerca predefinita su titolo e descrizione, termini in OR, stemming e stopword inglesi solo su quei due campi, nessun boost.
- I giudizi di rilevanza definitivi sono in `benchmark/judgments.csv` e li dà Filippo. Le proposte dell'AI vanno solo in `benchmark/judgments_ai.csv`: non mescolare i due file.
- Un motore alla volta, con i test. Filippo deve saper spiegare ogni parte all'esame.
