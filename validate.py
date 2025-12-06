import os
import sys
import json
from pathlib import Path
import analyze

def get_score_and_info(path):
    try:
        results = analyze.analyze_file(str(path), [])
        scores = [r["combined_badness_score"] for r in results if r.get("combined_badness_score") is not None]
        
        compiler_info = {}
        if results and "compiler_diagnostics" in results[0]:
            cd = results[0]["compiler_diagnostics"]
            compiler_info = {
                "compiler": cd.get("compiler"),
                "flags": cd.get("diagnostic_flags")
            }
            
        return (sum(scores) / len(scores) if scores else 0.0), compiler_info
    except:
        return 0.0, {}

def main():
    base = Path(os.path.dirname(__file__))
    stats = {
        "metadata": {"compiler": "unknown", "flags": []},
        "passed": 0, "caution": 0, "failed": 0, "total": 0, 
        "data": []
    }
    dataset_base = base / "dataset"

    for i in range(1, 161):
        name = f"sample_{i:02d}.cpp"
        norm = dataset_base / "normal" / name
        spag = dataset_base / "spaghetti" / name

        if not norm.exists() or not spag.exists(): continue

        stats["total"] += 1
        n_score, _ = get_score_and_info(norm)
        s_score, info = get_score_and_info(spag)
        
        if info and stats["metadata"]["compiler"] == "unknown":
            stats["metadata"] = info
        
        status = "passed" if s_score > n_score else "caution" if s_score == n_score else "failed"
        stats[status] += 1
        
        print(f"{name}: N={n_score:.3f}, S={s_score:.3f} -> {status.upper()}")
        stats["data"].append({"name": name, "n_score": n_score, "s_score": s_score, "status": status})

    with open("validation_results.json", "w") as f:
        json.dump(stats, f, indent=2)

    print(f"\nSummary: {stats['passed']} Passed, {stats['caution']} Caution, {stats['failed']} Failed")
    print(f"Metadata: {stats['metadata']}")
    sys.exit(1 if stats["failed"] > 0 else 0)

if __name__ == "__main__":
    main()
