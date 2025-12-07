#!/usr/bin/env python3
import os
import json
import numpy as np
import analyze
from pathlib import Path
# import matplotlib.pyplot as plt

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

base = Path(os.path.dirname(__file__))
dataset_base = base / "dataset"

def process_sample(i):
    name = f"sample_{i:02d}.cpp"
    norm = dataset_base / "normal" / name
    spag = dataset_base / "spaghetti" / name
    if not norm.exists() or not spag.exists():
        return None
    n_scores, _ = get_scores_and_info(norm)
    s_scores, _ = get_scores_and_info(spag)
    return (i, ((n_scores[0], s_scores[0]), (n_scores[1], s_scores[1]), (n_scores[2], s_scores[2])))

if __name__ == "__main__":
    thresholds = np.linspace(0.1, 0.9, 50)

    from concurrent.futures import ThreadPoolExecutor, as_completed
    
    train_data, test_data = [], []
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(process_sample, i): i for i in range(1, 161)}
        done = 0
        for future in as_completed(futures):
            done += 1
            print(f"  {done}/160...", end="\r")
            res = future.result()
            if res:
                i, data = res
                if i <= 50:
                    train_data.append(data)
                else:
                    test_data.append(data)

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

    # plot_pairs = [d[2] for d in train_data]
    # acc_list, prec_list, rec_list, f1_list = [], [], [], []
    # for t in thresholds:
    #     m = evaluate_on_test(plot_pairs, t)
    #     acc_list.append(m["Accuracy"])
    #     prec_list.append(m["Precision"])
    #     rec_list.append(m["Recall"])
    #     f1_list.append(m["F1"])
    # 
    # plt.figure(figsize=(10, 6))
    # plt.plot(thresholds, acc_list, label="Accuracy vs Threshold")
    # plt.plot(thresholds, prec_list, label="Precision vs Threshold")
    # plt.plot(thresholds, rec_list, label="Recall vs Threshold")
    # plt.plot(thresholds, f1_list, label="F1 vs Threshold")
    # plt.xlabel("Threshold")
    # plt.ylabel("Score")
    # plt.title("Metrics vs Threshold")
    # plt.legend()
    # plt.grid()
    # plt.show()
