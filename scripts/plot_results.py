"""Sinh 3 biểu đồ thực nghiệm PNG cho báo cáo bài tập lớn TimeTabler."""
from __future__ import annotations

import csv
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

RESULTS_CSV = Path(__file__).resolve().parents[1] / "results" / "itc2007_benchmark.csv"
OUT_DIR = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\TimeTabler_report\figs")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def main() -> None:
    rows = []
    with RESULTS_CSV.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(r)

    names = [r["instance"] for r in rows]
    x = np.arange(len(names))

    # Fig 1: Lower/Upper bounds (clique ω, DSATUR, WP)
    plt.rcParams.update({"font.size": 10})
    fig, ax = plt.subplots(figsize=(11, 4.6))
    w = 0.27
    clique = [int(r["clique_lb"]) for r in rows]
    dsat = [int(r["dsatur_colors"]) for r in rows]
    wp = [int(r["wp_colors"]) for r in rows]
    slots = [int(r["n_slots"]) for r in rows]

    ax.bar(x - w, clique, w, label="Cận dưới clique ω(G)", color="#1B365D")
    ax.bar(x, dsat, w, label="DSATUR", color="#2D6A9F")
    ax.bar(x + w, wp, w, label="Welsh–Powell", color="#6BAED6")
    ax.plot(x, slots, "r--o", linewidth=1.3, markersize=4, label="Số ca |S| khả dụng")
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=45, ha="right")
    ax.set_ylabel("Số màu / Số ca")
    ax.set_title("So sánh cận dưới clique ω(G), DSATUR và Welsh–Powell trên 21 bộ ITC 2007 Track 3")
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.18), frameon=False)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig1_coloring_bounds.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Fig 2: SA penalty before vs after (only feasible instances)
    feas = [r for r in rows if int(r["bt_feasible"]) == 1]
    f_names = [r["instance"] for r in feas]
    fx = np.arange(len(f_names))
    p_init = [int(r["sa_penalty_init"]) for r in feas]
    p_after = [int(r["sa_penalty"]) for r in feas]

    fig, ax = plt.subplots(figsize=(11, 4.6))
    bw = 0.38
    ax.bar(fx - bw / 2, p_init, bw, label="Hàm phạt ban đầu (Backtracking)", color="#94A3B8")
    ax.bar(fx + bw / 2, p_after, bw, label="Sau SA chuỗi Kempe (20.000 vòng)", color="#0F766E")
    ax.set_xticks(fx)
    ax.set_xticklabels(f_names, rotation=45, ha="right")
    ax.set_ylabel("Hàm phạt mềm Π(σ)")
    ax.set_title("Hiệu quả tối ưu ràng buộc mềm của SA chuỗi Kempe trên các bộ khả thi")
    ax.legend(ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.18), frameon=False)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig2_sa_penalty.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Fig 3: CP-SAT UB vs LB (finite UB only)
    cp_rows = [
        r for r in rows if r["cpsat_UB"] not in ("inf", "", "None")
    ]
    c_names = [r["instance"] for r in cp_rows]
    cx = np.arange(len(c_names))
    ubs = [float(r["cpsat_UB"]) for r in cp_rows]
    lbs = [float(r["cpsat_LB"]) for r in cp_rows]

    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.bar(cx - bw / 2, ubs, bw, label="Cận trên UB (CP-SAT)", color="#B45309")
    ax.bar(cx + bw / 2, lbs, bw, label="Cận dưới LB (CP-SAT)", color="#1D4ED8")
    ax.set_xticks(cx)
    ax.set_xticklabels(c_names, rotation=45, ha="right")
    ax.set_ylabel("Giá trị mục tiêu (2 × số tiết ca cuối ngày)")
    ax.set_title("Đối chứng UB và LB của OR-Tools CP-SAT (giới hạn 60s/bộ)")
    ax.legend(ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.18), frameon=False)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig3_cpsat_ub_lb.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved 3 charts to {OUT_DIR}")


if __name__ == "__main__":
    main()
