#!/usr/bin/env python3

import os
import sys
import json
import numpy as np
import analyze
from pathlib import Path
import matplotlib.pyplot as plt


def get_score_and_info(path):
    try:
        results, score = analyze.analyze_file(str(path), [])

        compiler_info = {}
        if results and "compiler_diagnostics" in results[0]:
            cd = results[0]["compiler_diagnostics"]
            compiler_info = {
                "compiler": cd.get("compiler"),
                "flags": cd.get("diagnostic_flags")
            }

        return score, compiler_info

    except Exception:
        return 0.0, {}


def main():
    base = Path(os.path.dirname(__file__))
    dataset_base = base / "dataset"

    thresholds = np.linspace(0.1, 0.9, 50)
    # roc_points = []      # (FPR, TPR)
    f1_results = []      # (threshold, f1)

    for threshold in thresholds:
        TP, FP, TN, FN = 0, 0, 0, 0

        for i in range(1, 51):
            name = f"sample_{i:02d}.cpp"
            norm = dataset_base / "normal" / name
            spag = dataset_base / "spaghetti" / name

            if not norm.exists() or not spag.exists():
                continue

            nscore, _ = get_score_and_info(norm)
            sscore, _ = get_score_and_info(spag)

            # normal = negative (0)
            if nscore > threshold:
                FP += 1
            else:
                TN += 1

            # spaghetti = positive (1)
            if sscore > threshold:
                TP += 1
            else:
                FN += 1

        # rates
        precision = TP / (TP + FP) if (TP + FP) else 0.0
        recall = TP / (TP + FN) if (TP + FN) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        print(f"Threshold: {threshold:.3f} -> Precision={precision:.3f}, Recall={recall:.3f}, F1={f1:.3f}")

        # store F1 scores
        f1_results.append((threshold, f1))

        # # ROC points
        # TPR = recall
        # FPR = FP / (FP + TN) if (FP + TN) else 0.0
        # roc_points.append((FPR, TPR))

    # sort ROC by FPR
    # roc_points = sorted(roc_points, key=lambda x: x[0])

    # compute AUROC
    # xs, ys = zip(*roc_points)
    # auroc = np.trapezoid(ys, xs)

    # best threshold
    best_t, best_f1 = max(f1_results, key=lambda x: x[1])

    print(f"\nBest Threshold: {best_t:.3f} (F1={best_f1:.3f})")
    # print(f"AUROC: {auroc:.4f}")

    # Plot ROC
    # plt.figure()
    # plt.plot(xs, ys, label=f"ROC (AUROC={auroc:.3f})")
    # plt.plot([0, 1], [0, 1], linestyle='--')  # diagonal
    # plt.xlabel("False Positive Rate")
    # plt.ylabel("True Positive Rate")
    # plt.title("ROC Curve")
    # plt.legend()
    # plt.grid()
    # plt.show()


if __name__ == "__main__":
    main()
