#!/usr/bin/env python3

import os
import json
from pathlib import Path
from CompilerWarnings.compiler_warnings import compile_and_collect_warnings


def get_score(file_path):
    try:
        return compile_and_collect_warnings(str(file_path)).get("badness_score", 0.0)
    except:
        return 0.0

if __name__ == "__main__":
    base = Path(os.path.dirname(__file__)) / "dataset"
    passed, caution, failed = [], [], []
    all_samples = []
    
    for i in range(1, 161):
        name = f"sample_{i:02d}.cpp"
        norm = base / "normal" / name
        spag = base / "spaghetti" / name
        if not norm.exists() or not spag.exists():
            continue
        
        n_score = get_score(norm)
        s_score = get_score(spag)
        
        if s_score > n_score:
            status = "passed"
            passed.append(name)
        elif s_score == n_score:
            status = "caution"
            caution.append(name)
        else:
            status = "failed"
            failed.append(name)
        
        all_samples.append({
            "sample": name,
            "normal_score": n_score,
            "spaghetti_score": s_score,
            "status": status
        })
        print(f"Processed {i}/160...", end="\r")
    
    print(f"Passed = {len(passed)}")
    print(f"Caution = {len(caution)}")
    print(f"Failed = {len(failed)}")
    print(f"Total = {len(passed) + len(caution) + len(failed)}")
    
    with open("correctness.json", "w") as f:
        json.dump(all_samples, f, indent=2)
