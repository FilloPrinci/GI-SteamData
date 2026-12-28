# GI-SteamData

Confronto di tre sistemi di ricerca full-text (**PostgreSQL**, **PyLucene**, **Whoosh**) su un catalogo di giochi Steam. Progetto per l'esame di Gestione dell'Informazione, UNIMORE.

## Stato

- [x] Struttura, ambiente e preparazione dei dati
- [x] Motore Whoosh (BM25F, TF-IDF)
- [x] Motore PostgreSQL (`ts_rank`, `ts_rank_cd`)
- [x] Motore PyLucene (BM25, TF-IDF)
- [x] Benchmark: 10 UIN, metriche e grafici
- [ ] Giudizi di rilevanza confermati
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
python -m steamsearch.cli index postgres
python -m steamsearch.cli index pylucene
python -m steamsearch.cli search postgres "open world survival" --ranking ts_rank_cd
```

| Motore | Ranking |
|---|---|
| `whoosh` | `bm25`, `tfidf` |
| `postgres` | `ts_rank`, `ts_rank_cd` |
| `pylucene` | `bm25`, `tfidf` |

Le query si scrivono allo stesso modo in tutti i motori:

| Query | Significato |
|---|---|
| `zombie survival` | almeno uno dei due termini, in titolo o descrizione |
| `"open world"` | frase esatta |
| `tags:horror AND zombie` | campo specifico più testo libero |
| `zombie AND NOT tags:horror` | esclusione |
| `surviv*` | prefisso |

Se mescoli AND e OR usa le parentesi, per esempio `(ghosts OR crops) AND dark`: senza, Lucene interpreta la precedenza in modo diverso dagli altri due.

Campi disponibili: `title`, `description`, `genres`, `tags`, `categories`, `developers`, `publishers`.

PostgreSQL non prevede la ricerca su campi nel suo linguaggio: la sintassi `campo:valore` è tradotta in SQL da `steamsearch/engines/postgres_query.py`.

## Benchmark

Le 10 UIN, con descrizione, caratteristica e query, sono in `benchmark/uin.txt`.

```bash
python -m steamsearch.judge
```

Raccoglie i primi 10 risultati di ogni configurazione e chiede un voto per ogni gioco: 0 non pertinente, 1 in parte, 2 pertinente. L'ordine è casuale e non si vede quale motore ha trovato il gioco, per non influenzare il voto. I voti sono salvati subito in `benchmark/judgments.csv`: si può smettere e riprendere quando si vuole. Con `--review 1 3` si rivedono i voti delle UIN 1 e 3: Invio conferma quello attuale.

I voti delle UIN 1-6 sono stati dati a mano. Per 96 giochi delle UIN 7-10 li ha proposti l'AI (`benchmark/judgments_ai.csv`) e sono stati confermati senza modifiche.

```bash
python -m steamsearch.evaluate
```

Esegue le 10 query sulle 6 configurazioni e salva in `results/` le misure per ogni query, le medie e i grafici.

| Misura | Cosa dice |
|---|---|
| P@10 | quanti dei primi 10 risultati sono pertinenti (voto 2) |
| MAP | come P@10, ma premia chi mette i pertinenti più in alto |
| NDCG@10 | quanto la classifica si avvicina a quella ideale, usando anche i voti 1 |

Il numero totale di giochi pertinenti è stimato dai soli giochi votati.

## Test

```bash
python -m pytest
```

## Uso dell'AI

Codice, test e documentazione scritti con Claude (Anthropic), su indicazioni e scelte di Filippo.
