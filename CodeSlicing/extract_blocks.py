#!/usr/bin/env python3

import sys
import json
import os
from clang import cindex

import platform
import ctypes.util

def try_load_clang():
    if cindex.Config.library_file:
        return
    
    lib_name = "clang"
    if platform.system() == "Windows":
        lib_name = "libclang"
    
    path = ctypes.util.find_library(lib_name)
    if path:
        if os.path.exists(path):
             cindex.Config.set_library_file(path)
             return

    system = platform.system()
    possible_paths = []

    if system == "Windows":
        possible_paths = [
            "C:\\Program Files\\LLVM\\bin\\libclang.dll",
            "C:\\Program Files (x86)\\LLVM\\bin\\libclang.dll",
        ]
    elif system == "Darwin":
        possible_paths = [
            "/opt/homebrew/opt/llvm/lib/libclang.dylib",
            "/usr/local/opt/llvm/lib/libclang.dylib",
            "/Library/Developer/CommandLineTools/usr/lib/libclang.dylib",
        ]
    elif system == "Linux":
        possible_paths = [
            "/usr/lib/llvm-14/lib/libclang.so.1",
            "/usr/lib/llvm-13/lib/libclang.so.1",
            "/usr/lib/x86_64-linux-gnu/libclang-14.so.1",
            "/usr/lib/libclang.so",
        ]

    for p in possible_paths:
        if os.path.exists(p):
            cindex.Config.set_library_file(p)
            return

    try:
        import libclang
    except ImportError:
        pass

try_load_clang()

def load_file_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()

def linecol_to_offset(source_text, line, col):
    lines = source_text.splitlines(keepends=True)
    if line - 1 >= len(lines):
        return len(source_text)
    offset = sum(len(lines[i]) for i in range(line - 1))
    offset += max(0, col - 1)
    return offset

# Node kinds we treat as function-like
FUNCTION_KINDS = {
    cindex.CursorKind.FUNCTION_DECL,
    cindex.CursorKind.CXX_METHOD,
    cindex.CursorKind.CONSTRUCTOR,
    cindex.CursorKind.DESTRUCTOR,
    cindex.CursorKind.FUNCTION_TEMPLATE,
}

# Parent kinds to include if method needs class definition
PARENT_CLASS_KINDS = {
    cindex.CursorKind.CLASS_DECL,
    cindex.CursorKind.STRUCT_DECL,
    cindex.CursorKind.CLASS_TEMPLATE,
}

def get_source_snippet(source_text, start, end):
    # start and end are (line, column) pairs (1-based)
    s_off = linecol_to_offset(source_text, start[0], start[1])
    e_off = linecol_to_offset(source_text, end[0], end[1])
    return source_text[s_off:e_off]

def make_wrapper(preamble, snippet, add_main=True):
    wrapper = []
    # basic preamble
    wrapper.append("#include <iostream>")
    wrapper.append("using namespace std;")
    if preamble:
        wrapper.append(preamble)
    wrapper.append("\n// --- extracted snippet begin ---\n")
    wrapper.append(snippet)
    wrapper.append("\n// --- extracted snippet end ---\n")
    if add_main:
        wrapper.append("int main(){ return 0; }")
    return "\n".join(wrapper)

def extract_units(filename, clang_args):
    index = cindex.Index.create()
    tu = index.parse(filename, args=clang_args)
    src_text = load_file_text(filename)

    units = []
    uid = 0

    def visit(node, parent=None):
        nonlocal uid
        try:
            kind = node.kind
        except Exception:
            return

        if kind in FUNCTION_KINDS and node.is_definition():
            start = (node.extent.start.line, node.extent.start.column)
            end   = (node.extent.end.line,   node.extent.end.column)
            raw = get_source_snippet(src_text, start, end)

            preamble = ""
            parent = node.semantic_parent
            if parent and parent.kind in PARENT_CLASS_KINDS:
                pstart = (parent.extent.start.line, parent.extent.start.column)
                pend   = (parent.extent.end.line,   parent.extent.end.column)
                parent_text = get_source_snippet(src_text, pstart, pend)
                if parent_text.strip() and parent_text not in raw:
                    preamble = parent_text

            name = node.spelling or "<anon>"
            qname = node.get_usr() or name

            wrapper = make_wrapper(preamble, raw, name not in ["main", "Main"])

            units.append({
                "id": uid,
                "kind": str(kind).split(".")[-1],
                "name": name,
                "usr": qname,
                "start_line": start[0],
                "end_line": end[0],
                "raw_source": raw,
                "wrapper_source": wrapper
            })
            uid += 1
        
        for c in node.get_children():
            visit(c, node)

    visit(tu.cursor)
    return units


def main():
    if len(sys.argv) < 2:
        print("Usage: python extract_blocks.py file.cpp -- [clang args]")
        sys.exit(1)
    if "--" in sys.argv:
        idx = sys.argv.index("--")
        source_file = sys.argv[1]
        clang_args = sys.argv[idx+1:]
    else:
        source_file = sys.argv[1]
        clang_args = []

    units = extract_units(source_file, clang_args)
    print(json.dumps(units, indent=2))

if __name__ == "__main__":
    main()
