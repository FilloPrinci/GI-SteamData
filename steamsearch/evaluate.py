"""Esegue il benchmark su tutte le configurazioni e salva tabelle e grafici."""

from pathlib import Path

import pandas as pd

from steamsearch import metrics
from steamsearch.config import AI_JUDGMENTS_PATH, JUDGMENTS_PATH, RESULTS_DIR, UIN_PATH
from steamsearch.engines import ENGINES, load_engine
from steamsearch.judge import POOL_DEPTH, read_judgments
from steamsearch.uin import read_uins

K = POOL_DEPTH  # oltre questa profondità i giochi non hanno un voto
MEASURES = {"P": f"P@{K}", "AP": "MAP", "NDCG": f"NDCG@{K}"}
NAMES = {"whoosh": "Whoosh", "postgres": "PostgreSQL", "pylucene": "PyLucene"}
RANKING_NAMES = {"bm25": "BM25", "tfidf": "TF-IDF"}
COLORS = {"whoosh": "#257de0", "postgres": "#f47230", "pylucene": "#00b894"}
TEXT, MUTED, GRID = "#191919", "#666666", "#e4e4e4"


def run() -> tuple[pd.DataFrame, int]:
    """Calcola le misure per ogni UIN e configurazione.

    Restituisce anche quanti risultati hanno solo il voto proposto dall'AI.
    """
    confirmed = read_judgments(JUDGMENTS_PATH)
    votes = read_judgments(AI_JUDGMENTS_PATH) | confirmed
    engines = [load_engine(name) for name in ENGINES]
    rows, unconfirmed = [], set()
    for uin in read_uins(UIN_PATH):
        all_votes = [vote for (number, _), vote in votes.items() if number == uin.number]
        for engine in engines:
            for ranking in engine.rankings:
                keys = [(uin.number, result.app_id)
                        for result in engine.search(uin.query, ranking, K)]
                missing = [app_id for _, app_id in keys if (uin.number, app_id) not in votes]
                if missing:
                    raise ValueError(
                        f"UIN {uin.number}: mancano i voti di {len(missing)} giochi. "
                        "Completa con 'python -m steamsearch.judge'")
                unconfirmed.update(key for key in keys if key not in confirmed)
                found = [votes[key] for key in keys]
                rows.append({
                    "uin": uin.number, "engine": engine.name, "ranking": ranking,
                    "P": metrics.precision(found, K),
                    "AP": metrics.average_precision(found, all_votes, K),
                    "NDCG": metrics.ndcg(found, all_votes, K),
                })
    return pd.DataFrame(rows), len(unconfirmed)


def label(engine: str, ranking: str) -> str:
    return f"{NAMES[engine]} {RANKING_NAMES.get(ranking, ranking)}"


def decimal(value: float) -> str:
    """Due cifre con la virgola, come si usa in italiano."""
    return f"{value:.2f}".replace(".", ",")


def summarize(table: pd.DataFrame) -> pd.DataFrame:
    """Media delle misure sulle UIN, una riga per configurazione."""
    return table.groupby(["engine", "ranking"], sort=False)[list(MEASURES)].mean()


def plot_summary(summary: pd.DataFrame, path: Path) -> None:
    """Barre con le medie: un riquadro per misura, un colore per motore."""
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(1, len(MEASURES), figsize=(12, 3.8), sharey=True)
    labels = [label(*index) for index in summary.index]
    colors = [COLORS[engine] for engine, _ in summary.index]
    for axis, (column, title) in zip(axes, MEASURES.items()):
        bars = axis.barh(labels, summary[column], height=0.55, color=colors)
        axis.bar_label(bars, labels=[decimal(v) for v in summary[column]], padding=4, color=TEXT, fontsize=10)
        axis.set_title(title, loc="left", color=TEXT, fontsize=12, fontweight="bold")
        axis.set_xlim(0, 1.12)
        axis.set_xticks([0, 0.5, 1], ["0", "0,5", "1"])
        axis.grid(axis="x", color=GRID, linewidth=0.8)
        axis.set_axisbelow(True)
        axis.tick_params(length=0, colors=MUTED)
        axis.spines[:].set_visible(False)
    axes[0].invert_yaxis()
    axes[0].tick_params(axis="y", labelcolor=TEXT, labelsize=11)
    figure.tight_layout(w_pad=2)
    figure.savefig(path, dpi=200, facecolor="white")
    plt.close(figure)


def plot_heatmap(table: pd.DataFrame, path: Path) -> None:
    """NDCG di ogni UIN: fa vedere dove i motori si comportano diversamente."""
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    grid = table.pivot_table(index="uin", columns=["engine", "ranking"], values="NDCG", sort=False)
    queries = {uin.number: uin.query for uin in read_uins(UIN_PATH)}
    blues = LinearSegmentedColormap.from_list("blues", ["#cce3fd", "#338ced", "#0e3d7e"])
    figure, axis = plt.subplots(figsize=(12, 6))
    axis.pcolormesh(grid.to_numpy(), cmap=blues, vmin=0, vmax=1, edgecolor="white", linewidth=2)
    for row, values in enumerate(grid.to_numpy()):
        for column, value in enumerate(values):
            axis.text(column + 0.5, row + 0.5, decimal(value), ha="center", va="center",
                      fontsize=10, color="white" if value > 0.6 else TEXT)
    axis.set_xticks([i + 0.5 for i in range(grid.shape[1])],
                    [label(*column).replace(" ", "\n", 1) for column in grid.columns])
    axis.set_yticks([i + 0.5 for i in range(grid.shape[0])],
                    [f"{number}.  {queries[number]}" for number in grid.index])
    axis.invert_yaxis()
    axis.xaxis.tick_top()
    axis.tick_params(length=0, labelcolor=TEXT, labelsize=10)
    axis.spines[:].set_visible(False)
    axis.set_title(f"NDCG@{K} per ogni ricerca", loc="left", color=TEXT, fontsize=12,
                   fontweight="bold", pad=14)
    figure.tight_layout()
    figure.savefig(path, dpi=200, facecolor="white")
    plt.close(figure)


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")
    table, unconfirmed = run()
    summary = summarize(table)
    RESULTS_DIR.mkdir(exist_ok=True)
    table.round(4).to_csv(RESULTS_DIR / "metrics_by_uin.csv", index=False)
    summary.round(4).to_csv(RESULTS_DIR / "metrics_summary.csv")
    plot_summary(summary, RESULTS_DIR / "summary.png")
    plot_heatmap(table, RESULTS_DIR / "ndcg_by_uin.png")
    print(summary.rename(columns=MEASURES).round(3).to_string())
    print(f"\nTabelle e grafici salvati in {RESULTS_DIR}")
    if unconfirmed:
        print(f"PROVVISORIO: {unconfirmed} giochi hanno solo il voto proposto dall'AI. "
              "Confermali con 'python -m steamsearch.judge'")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f"Errore: {error}") from None
