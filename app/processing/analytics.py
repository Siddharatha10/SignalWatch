import os
import numpy as np
import matplotlib
matplotlib.use("Agg")  # no display available in this environment
import matplotlib.pyplot as plt

from app.config import OUTPUT_DIR


def company_score_stats(scores: list[float]) -> dict:
    """Mean, median, standard deviation, 90th percentile of company risk scores."""
    if not scores:
        return {"mean": 0.0, "median": 0.0, "std_dev": 0.0, "p90": 0.0}
    arr = np.array(scores, dtype=float)
    return {
        "mean": round(float(np.mean(arr)), 2),
        "median": round(float(np.median(arr)), 2),
        "std_dev": round(float(np.std(arr)), 2),
        "p90": round(float(np.percentile(arr, 90)), 2),
    }


def plot_top_companies(companies: list[dict], top_n: int = 10,
                        out_path: str | None = None) -> str:
    """Bar chart of the top N companies by risk score. Returns the file path."""
    out_path = out_path or os.path.join(OUTPUT_DIR, "top_company_risks.png")
    top = sorted(companies, key=lambda c: c["risk_score"], reverse=True)[:top_n]

    names = [c["company_name"] for c in top]
    scores = [c["risk_score"] for c in top]
    colors = ["#d64545" if c["risk_level"] == "High"
              else "#d99a2b" if c["risk_level"] == "Medium"
              else "#3f9c5e" for c in top]

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.barh(names, scores, color=colors)
    ax.invert_yaxis()  # highest risk at the top
    ax.set_xlabel("Company Risk Score")
    ax.set_title(f"Top {len(top)} Companies by Risk Score")
    ax.set_xlim(0, 100)

    for bar, score in zip(bars, scores):
        ax.text(bar.get_width() + 1, bar.get_y() + bar.get_height() / 2,
                 f"{score:.2f}", va="center", fontsize=9)

    fig.tight_layout()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path
