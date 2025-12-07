#!/usr/bin/env python3
"""
Generate an Excel file with AST metrics for every sample listed in
`dataset/metadata.json`.

Output: `metrics_all_samples.xlsx` in the repository root.

Usage:
  pip install clang libclang pandas openpyxl
  python3 scripts/generate_metrics_excel.py

Each row is one sample; columns include sample id/name/file/label and
all flattened metrics from `AST Generation/generate_updated_metrics.py`.
"""

from __future__ import annotations
import os
import sys
import json
import math
from collections import defaultdict

# Make project AST Generation importable
THIS_DIR = os.path.dirname(os.path.dirname(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import importlib.util
# Load the generate_updated_metrics module from the folder with a space in its name
mod_path = os.path.join(os.path.dirname(__file__), '..', 'AST Generation', 'generate_updated_metrics.py')
mod_path = os.path.abspath(mod_path)
if not os.path.exists(mod_path):
    raise FileNotFoundError(f"Could not find generate_updated_metrics.py at {mod_path}")
spec = importlib.util.spec_from_file_location('generate_updated_metrics', mod_path)
gen_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen_mod)
ASTMetrics = gen_mod.ASTMetrics
try_load_clang = gen_mod.try_load_clang

import re
import pandas as pd


def flatten_metrics(d: dict, parent_key: str = "") -> dict:
    out = {}
    for k, v in d.items():
        # normalize key: replace spaces and slashes with underscores
        clean_k = re.sub(r"[^0-9A-Za-z_]+", "_", k).strip("_")
        new_key = f"{parent_key}__{clean_k}" if parent_key else clean_k
        if isinstance(v, dict):
            out.update(flatten_metrics(v, new_key))
        else:
            out[new_key] = v
    return out


def safe_float(x):
    try:
        return float(x)
    except Exception:
        return x


def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    metadata_path = os.path.join(repo_root, 'dataset', 'metadata.json')
    if not os.path.exists(metadata_path):
        print('dataset/metadata.json not found. Run this from the repo root or adjust path.')
        sys.exit(1)

    with open(metadata_path) as f:
        meta = json.load(f)

    samples = meta.get('samples', [])

    # ensure libclang is locatable
    try_load_clang()

    rows = []
    for s in samples:
        file_rel = s.get('file')
        if not file_rel:
            continue
        file_path = os.path.join(repo_root, file_rel)
        label = 'spaghetti' if s.get('is_spaghetti') else 'normal'

        base = {
            'id': s.get('id'),
            'name': s.get('name'),
            'file': file_rel,
            'label': label,
            'algorithm': s.get('algorithm'),
            'category': s.get('category')
        }

        if not os.path.exists(file_path):
            base['_error'] = 'file-not-found'
            rows.append(base)
            continue

        try:
            metrics = ASTMetrics(file_path)
            import clang.cindex
            index = clang.cindex.Index.create()
            tu = index.parse(file_path, args=['-std=c++17'])
            metrics.traverse(tu.cursor)
            m = metrics.get_results()
            flat = flatten_metrics(m)
            # ensure numeric conversion where possible
            for k, v in flat.items():
                flat[k] = safe_float(v)
            base.update(flat)
        except Exception as e:
            base['_error'] = str(e)

        rows.append(base)

    if not rows:
        print('No samples processed.')
        sys.exit(0)

    df = pd.DataFrame(rows)
    out_path = os.path.join(repo_root, 'metrics_all_samples.xlsx')
    df.to_excel(out_path, index=False)
    print(f'Wrote: {out_path} ({len(df)} rows)')


if __name__ == '__main__':
    main()
