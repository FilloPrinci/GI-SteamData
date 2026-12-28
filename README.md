# GI-SteamData

Confronto di tre sistemi di ricerca full-text (**PostgreSQL**, **PyLucene**, **Whoosh**) su un catalogo di giochi Steam. Progetto per l'esame di Gestione dell'Informazione, UNIMORE.

## Stato

- [x] Struttura, ambiente e preparazione dei dati
- [x] Motore Whoosh (BM25F, TF-IDF)
- [ ] Motore PostgreSQL (`ts_rank`, `ts_rank_cd`)
- [ ] Motore PyLucene (BM25, TF-IDF)
- [ ] Benchmark: 10 UIN, giudizi di rilevanza, metriche, grafici
- [ ] Pagina web di confronto

## Installazione

Su Fedora, una volta sola:

```bash
sudo dnf install postgresql-server java-devel gcc-c++ python3-devel
./setup.sh
```

Serve Java 21 o successivo. Lo script crea l'ambiente Python, compila PyLucene e avvia un PostgreSQL privato nella cartella del progetto. Alla fine deve stampare `[OK]` per tutti e tre i sistemi.

A ogni nuova sessione di lavoro:

```bash
source .venv/bin/activate
scripts/db.sh start    # per spegnerlo: scripts/db.sh stop
```

PyLucene non è su PyPI: `scripts/build_pylucene.py` scarica i JAR ufficiali di Lucene e genera con JCC il modulo Python per le sole classi usate dal progetto.

## Preparazione dei dati

```bash
python scripts/prepare_dataset.py
```

Scarica il dataset, lo pulisce e salva 10.000 giochi in `data/processed/corpus.jsonl`. Il numero di giochi rimasti dopo ogni filtro è in `data/processed/corpus_stats.json`.

- **Filtri:** titolo, generi e tag presenti; descrizione di almeno 200 caratteri e in inglese; niente contenuti per adulti; niente duplicati.
- **Campione:** metà giochi più recensiti e metà casuali, con seme fisso per ottenere sempre lo stesso risultato.

Fonte: [FronkonGames/steam-games-dataset](https://huggingface.co/datasets/FronkonGames/steam-games-dataset), licenza CC BY 4.0.

## Uso

```bash
python -m steamsearch.cli index whoosh
python -m steamsearch.cli search whoosh "open world survival" --ranking bm25
```

Esempi di query per Whoosh:

| Query | Significato |
|---|---|
| `zombie survival` | almeno uno dei due termini, in titolo o descrizione |
| `"open world"` | frase esatta |
| `tags:horror AND zombie` | campo specifico più testo libero |
| `developers:valve` | solo un campo |
| `surviv*` | prefisso |

Campi disponibili: `title`, `description`, `genres`, `tags`, `categories`, `developers`, `publishers`.

## Test

```bash
python -m pytest
```
