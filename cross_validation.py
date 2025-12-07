#!/usr/bin/env python3

import os
import sys
import json
import numpy as np
import analyze
from pathlib import Path
import matplotlib.pyplot as plt

def get_scores_and_info(path):
    try:
        results, c_score, a_score, m_score = analyze.analyze_file(str(path), [], block_level=False)
        
        compiler_info = {}
        if results and "compiler_diagnostics" in results[0]:
            cd = results[0]["compiler_diagnostics"]
            compiler_info = {
                "compiler": cd.get("compiler"),
                "flags": cd.get("diagnostic_flags")
            }

        return (c_score, a_score, m_score), compiler_info

    except Exception:
        return (0.0, 0.0, 0.0), {}


def find_best_threshold(scores, thresholds):
    best_t = 0.5
    best_f1 = -1.0
    
    for t in thresholds:
        TP, FP, TN, FN = 0, 0, 0, 0
        for n_score, s_score in scores:
            if n_score > t:
                FP += 1
            else:
                TN += 1
            
            if s_score >= t:
                TP += 1
            else:
                FN += 1
            
        precision = TP / (TP + FP) if (TP + FP) else 0.0
        recall = TP / (TP + FN) if (TP + FN) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        
        if f1 > best_f1:
            best_f1 = f1
            best_t = t
    
    return best_t


def evaluate_on_test(scores, threshold):
    TP, FP, TN, FN = 0, 0, 0, 0
    
    for n_score, s_score in scores:
        if n_score > threshold:
            FP += 1
        else:
            TN += 1
        
        if s_score > threshold:
            TP += 1
        else:
            FN += 1
    
    acc = (TP + TN) / (TP + TN + FP + FN) if (TP + TN + FP + FN) else 0.0
    prec = TP / (TP + FP) if (TP + FP) else 0.0
    rec = TP / (TP + FN) if (TP + FN) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    
    return {"Accuracy": acc, "Precision": prec, "Recall": rec, "F1": f1}

if __name__ == "__main__":
    thresholds = np.linspace(0.1, 0.9, 50)
    
    base = Path(os.path.dirname(__file__))
    dataset_base = base / "dataset"

    # Collect scores for TRAINING (1-50) and TEST (51-160)
    train_data = []  # ((nc, sc), (na, sa), (nm, sm))
    test_data = []
    
    print("Collecting training data (1-50)...")
    for i in range(1, 51):
        name = f"sample_{i:02d}.cpp"
        norm = dataset_base / "normal" / name
        spag = dataset_base / "spaghetti" / name

        if not norm.exists() or not spag.exists():
            continue

        print(f"  Processed {i}/50...", end="\r")
        n_scores, _ = get_scores_and_info(norm)
        s_scores, _ = get_scores_and_info(spag)
        
        train_data.append((
            (n_scores[0], s_scores[0]), 
            (n_scores[1], s_scores[1]), 
            (n_scores[2], s_scores[2])
        ))

    print(f"\nCollecting test data (51-160)...")
    for i in range(51, 161):
        name = f"sample_{i:02d}.cpp"
        norm = dataset_base / "normal" / name
        spag = dataset_base / "spaghetti" / name

        if not norm.exists() or not spag.exists():
            continue

        print(f"  Processed {i}/160...", end="\r")
        n_scores, _ = get_scores_and_info(norm)
        s_scores, _ = get_scores_and_info(spag)
        
        test_data.append((
            (n_scores[0], s_scores[0]), 
            (n_scores[1], s_scores[1]), 
            (n_scores[2], s_scores[2])
        ))

    print(f"\nTrain: {len(train_data)}, Test: {len(test_data)}\n")

    metrics = ["Compiler", "AST", "Combined"]
    results = []
    
    for idx, metric in enumerate(metrics):
        train_pairs = [d[idx] for d in train_data]
        test_pairs = [d[idx] for d in test_data]
        
        best_t = find_best_threshold(train_pairs, thresholds)
        test_metrics = evaluate_on_test(test_pairs, best_t)
        
        results.append({
            "Metric": metric,
            "Threshold": best_t,
            **test_metrics
        })
        
    with open("validation_results.json", "w") as f:
        json.dump(results, f, indent=2)

    print("="*75)
    print(f"{'Metric':<10} | {'Threshold':<9} | {'Accuracy':<8} | {'Precision':<9} | {'Recall':<6} | {'F1':<6}")
    print("-" * 75)
    for r in results:
        print(f"{r['Metric']:<10} | {r['Threshold']:<9.3f} | {r['Accuracy']:<8.3f} | {r['Precision']:<9.3f} | {r['Recall']:<6.3f} | {r['F1']:<6.3f}")
    print("="*75)
