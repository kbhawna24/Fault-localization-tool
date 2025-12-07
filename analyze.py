#!/usr/bin/env python3
import json
import subprocess
import tempfile
import sys
import os
import math

def softmax(scores, alpha=3.0):
    if not scores:
        return 0.0
    weights = [math.exp(alpha*s) for s in scores]
    Z = sum(weights)
    weights = [w/Z for w in weights]
    return sum(w*s for w,s in zip(weights, scores))

def average_score(scores):
    if not scores:
        return 0.0
    return sum(scores) / len(scores)

def run_cmd(cmd, input=None):
    p = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE if input else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    out, err = p.communicate(input)
    return p.returncode, out, err


def analyze_file(source_file, clang_args, block_level=False):
    cwd = os.path.dirname(__file__)
    if block_level:
        path = os.path.join(cwd, "CodeSlicing/extract_blocks.py")
        extractor_cmd = [sys.executable, path, source_file]
        
        if clang_args:
            extractor_cmd += ["--"] + clang_args

        ret, out, err = run_cmd(extractor_cmd)

        if ret != 0:
            print("Extractor failed:", err)
            sys.exit(1)

        units = json.loads(out)

        results = []

        for u in units:
            code = u["wrapper_source"]
            with tempfile.NamedTemporaryFile(suffix=".cpp", delete=False) as tmp:
                tmp.write(code.encode("utf-8"))
                tmp_path = tmp.name

            path = os.path.join(cwd, "CompilerWarnings/compiler_warnings.py")
            ret, out, err = run_cmd([sys.executable, path, tmp_path])

            try:
                compiler_diagnostics = json.loads(out)
            except json.JSONDecodeError:
                compiler_diagnostics = {"error": "failed to parse compiler output", "raw": out}

            path = os.path.join(cwd, "AST Generation/generate_updated_metrics.py")
            ret, out, err = run_cmd([sys.executable, path, tmp_path])    

            try:
                ast_metrics = json.loads(out)
            except json.JSONDecodeError:
                ast_metrics = {"error": "failed to parse AST metrics output", "raw": out}

            try:
                compiler_badness_score = float(compiler_diagnostics["badness_score"])
                ast_badness_score = float(ast_metrics["ast_badness_score"])
                combined_badness_score = (compiler_badness_score + ast_badness_score) / 2
            except KeyError:
                combined_badness_score = None


            results.append({
                "id": u["id"],
                "name": u["name"],
                "kind": u["kind"],
                "start_line": u["start_line"],
                "end_line": u["end_line"],
                "compiler_diagnostics": compiler_diagnostics,
                "ast_metrics": ast_metrics,
                "combined_badness_score": combined_badness_score
            })

            os.remove(tmp_path)

        compiler_scores = []
        for r in results:
            if "compiler_diagnostics" in r and "badness_score" in r["compiler_diagnostics"]:
                compiler_scores.append(r["compiler_diagnostics"]["badness_score"])
        file_compiler_score = softmax(compiler_scores)

        ast_scores = []
        for r in results:
            if "ast_metrics" in r and "ast_metrics" in r["ast_metrics"] and "ast_badness_score" in r["ast_metrics"]:
                ast_scores.append(r["ast_metrics"]["ast_badness_score"])
        file_ast_score = softmax(ast_scores)

        combined_scores = [r["combined_badness_score"] for r in results if r.get("combined_badness_score") is not None]
        file_combined_score = softmax(combined_scores)

        return results, file_compiler_score, file_ast_score, file_combined_score
    
    else:
        path = os.path.join(cwd, "CompilerWarnings/compiler_warnings.py")
        ret, out, err = run_cmd([sys.executable, path, source_file])

        try:
            compiler_diagnostics = json.loads(out)
        except json.JSONDecodeError:
            compiler_diagnostics = {"error": "failed to parse compiler output", "raw": out}

        path = os.path.join(cwd, "AST Generation/generate_updated_metrics.py")
        ret, out, err = run_cmd([sys.executable, path, source_file])    

        try:
            ast_metrics = json.loads(out)
        except json.JSONDecodeError:
            ast_metrics = {"error": "failed to parse AST metrics output", "raw": out}

        try:
            compiler_badness_score = float(compiler_diagnostics["badness_score"])
            ast_badness_score = float(ast_metrics["ast_badness_score"])
            combined_badness_score = softmax([compiler_badness_score, ast_badness_score])
        except KeyError:
            combined_badness_score = None

        return {}, compiler_badness_score, ast_badness_score, combined_badness_score


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python analyze.py file.cpp -- [clang args]")
        sys.exit(1)

    if "--" in sys.argv:
        idx = sys.argv.index("--")
        source_file = sys.argv[1]
        clang_args = sys.argv[idx+1:]
    else:
        source_file = sys.argv[1]
        clang_args = []

    results = analyze_file(source_file, clang_args)
    print(json.dumps(results, indent=2))
