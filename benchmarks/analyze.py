"""Aggregate benchmark results and generate Matplotlib comparison charts."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt


def analyze_results(csv_path: Path, output_dir: Path) -> dict:
    with csv_path.open(encoding="utf-8") as fh:
        raw_rows = list(csv.DictReader(fh))

    grouped: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for row in raw_rows:
        grouped[(int(row["dataset_size"]), int(row["worker_replicas"]))].append(row)

    sizes = sorted({k[0] for k in grouped})
    configs = sorted({k[1] for k in grouped})

    summary: list[dict] = []
    for size in sizes:
        for p in configs:
            items = grouped.get((size, p), [])
            if not items:
                continue
            times = [float(i["elapsed_seconds"]) for i in items]
            tputs = [float(i["throughput"]) for i in items]
            spds = [float(i["speedup"]) for i in items]
            effs = [float(i["efficiency"]) for i in items]
            summary.append(
                {
                    "dataset_size": size,
                    "worker_replicas": p,
                    "label": "Secuencial" if p == 0 else f"P={p}",
                    "mean_time_s": round(statistics.mean(times), 4),
                    "std_time_s": round(statistics.pstdev(times), 4),
                    "mean_throughput": round(statistics.mean(tputs), 2),
                    "mean_speedup": round(statistics.mean(spds), 4),
                    "mean_efficiency_pct": round(statistics.mean(effs), 2),
                }
            )

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "summary_stats.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    # Markdown summary table
    md_lines = [
        "| Lote | Configuración | Tiempo medio (s) | Desv. Est. (s) | Throughput (docs/s) | Speedup | Eficiencia (%) |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in summary:
        md_lines.append(
            f"| {s['dataset_size']} | {s['label']} | {s['mean_time_s']:.4f} | "
            f"{s['std_time_s']:.4f} | {s['mean_throughput']:.2f} | "
            f"{s['mean_speedup']:.4f} | {s['mean_efficiency_pct']:.2f}% |"
        )
    (output_dir / "summary_table.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # Charts for distributed configs (P in {1, 2, 4}) and sequential baseline
    _plot_metric(
        summary,
        sizes,
        metric="mean_time_s",
        ylabel="Tiempo de ejecución (s)",
        title="Tiempo de ejecución vs. número de Workers",
        out_path=output_dir / "tiempo_vs_workers.png",
        include_seq=True,
    )
    _plot_metric(
        summary,
        sizes,
        metric="mean_speedup",
        ylabel="Speedup (T_seq / T_p)",
        title="Speedup vs. número de Workers",
        out_path=output_dir / "speedup_vs_workers.png",
        include_seq=False,
    )
    _plot_metric(
        summary,
        sizes,
        metric="mean_efficiency_pct",
        ylabel="Eficiencia (%)",
        title="Eficiencia paralela vs. número de Workers",
        out_path=output_dir / "eficiencia_vs_workers.png",
        include_seq=False,
    )
    _plot_metric(
        summary,
        sizes,
        metric="mean_throughput",
        ylabel="Throughput (docs/s)",
        title="Throughput vs. número de Workers",
        out_path=output_dir / "throughput_vs_workers.png",
        include_seq=True,
    )
    return {"summary": summary}


def _plot_metric(
    summary: list[dict],
    sizes: list[int],
    metric: str,
    ylabel: str,
    title: str,
    out_path: Path,
    include_seq: bool,
) -> None:
    plt.figure(figsize=(8, 5))
    for size in sizes:
        pts = [
            s
            for s in summary
            if s["dataset_size"] == size and (include_seq or s["worker_replicas"] > 0)
        ]
        pts.sort(key=lambda x: x["worker_replicas"])
        x_labels = [p["label"] for p in pts]
        y_vals = [p[metric] for p in pts]
        plt.plot(x_labels, y_vals, marker="o", linewidth=2, label=f"{size} XML")

    plt.title(title)
    plt.xlabel("Configuración")
    plt.ylabel(ylabel)
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Analizar benchmarks y generar gráficos.")
    parser.add_argument("--csv", type=Path, default=Path("benchmarks/results/benchmark_raw.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("benchmarks/results"))
    args = parser.parse_args()

    analyze_results(csv_path=args.csv, output_dir=args.output_dir)
    print(f"Análisis y gráficos generados en '{args.output_dir}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
