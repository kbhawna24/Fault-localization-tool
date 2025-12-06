#!/usr/bin/env python3

import sys
import json
import os
import platform
import ctypes.util
from clang import cindex

def try_load_clang():
    if cindex.Config.library_file:
        return
    
    lib_name = "clang"
    if platform.system() == "Windows":
        lib_name = "libclang"
    
    path = ctypes.util.find_library(lib_name)
    if path and os.path.exists(path):
        cindex.Config.set_library_file(path)
        return

    system = platform.system()

    if system == "Windows":
        paths = [
            "C:\\Program Files\\LLVM\\bin\\libclang.dll",
            "C:\\Program Files (x86)\\LLVM\\bin\\libclang.dll",
        ]
    elif system == "Darwin":
        paths = [
            "/opt/homebrew/opt/llvm/lib/libclang.dylib",
            "/usr/local/opt/llvm/lib/libclang.dylib",
            "/Library/Developer/CommandLineTools/usr/lib/libclang.dylib",
        ]
    else:
        paths = [
            "/usr/lib/llvm-14/lib/libclang.so.1",
            "/usr/lib/llvm-13/lib/libclang.so.1",
            "/usr/lib/x86_64-linux-gnu/libclang-14.so.1",
            "/usr/lib/libclang.so",
        ]

    for p in paths:
        if os.path.exists(p):
            cindex.Config.set_library_file(p)
            return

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

def get_source_snippet(source_text, start, end):
    s_off = linecol_to_offset(source_text, start[0], start[1])
    e_off = linecol_to_offset(source_text, end[0], end[1])
    return source_text[s_off:e_off]

FUNCTION_KINDS = {
    cindex.CursorKind.FUNCTION_DECL,
    cindex.CursorKind.CXX_METHOD,
    cindex.CursorKind.CONSTRUCTOR,
    cindex.CursorKind.DESTRUCTOR,
    cindex.CursorKind.FUNCTION_TEMPLATE,
}

PARENT_CLASS_KINDS = {
    cindex.CursorKind.CLASS_DECL,
    cindex.CursorKind.STRUCT_DECL,
    cindex.CursorKind.CLASS_TEMPLATE,
}

def get_function_signature(node):
    # base function name
    name = node.spelling or "<anon>"

    # parameters
    param_list = []
    for arg in node.get_arguments():
        t = arg.type.spelling
        nm = arg.spelling or ""
        param_list.append(f"{t} {nm}".strip())
    params = ", ".join(param_list)

    # return type
    try:
        ret = node.result_type.spelling
    except:
        # fallback
        ret = "auto"

    sig = f"{ret} {name}({params});"
    return sig

def make_wrapper(preamble, snippet, fwd_decls, add_main=True):
    wrapper = []
    wrapper.append("#include <iostream>")
    wrapper.append("using namespace std;")

    if preamble:
        wrapper.append("\n// --- enclosing type begin ---")
        wrapper.append(preamble.strip())
        wrapper.append("// --- enclosing type end ---\n")

    if fwd_decls:
        wrapper.append("// --- forward declarations ---")
        wrapper.extend(fwd_decls)
        wrapper.append("")

    wrapper.append("// --- extracted snippet begin ---")
    wrapper.append(snippet.strip())
    wrapper.append("// --- extracted snippet end ---")

    if add_main:
        wrapper.append("\nint main(){ return 0; }")

    return "\n".join(wrapper)


def extract_units(filename, clang_args):
    index = cindex.Index.create()
    tu = index.parse(filename, args=clang_args)
    src = load_file_text(filename)

    units = []
    uid = 0

    # first collect forward decl info
    all_functions = []

    def collect_signatures(node):
        if node.kind in FUNCTION_KINDS and node.is_definition():
            nm = node.spelling
            if nm and nm != "main":
                sig = get_function_signature(node)
                all_functions.append((nm, sig))
        for c in node.get_children():
            collect_signatures(c)

    collect_signatures(tu.cursor)

    # now extract code
    def visit(node):
        nonlocal uid

        if node.kind in FUNCTION_KINDS and node.is_definition():
            name = node.spelling or "<anon>"
            start = (node.extent.start.line, node.extent.start.column)
            end   = (node.extent.end.line,   node.extent.end.column)
            raw = get_source_snippet(src, start, end)

            # class/struct context
            preamble = ""
            parent = node.semantic_parent
            if parent and parent.kind in PARENT_CLASS_KINDS:
                pstart = (parent.extent.start.line, parent.extent.start.column)
                pend   = (parent.extent.end.line,   parent.extent.end.column)
                preamble = get_source_snippet(src, pstart, pend)

            # forward declarations for all other fns
            fwd = [sig for (nm, sig) in all_functions if nm != name]

            wrapper = make_wrapper(
                preamble=preamble,
                snippet=raw,
                fwd_decls=fwd,
                add_main = (name not in ["main", "Main"])
            )

            units.append({
                "id": uid,
                "name": name,
                "kind": str(node.kind).split(".")[-1],
                "start_line": start[0],
                "end_line": end[0],
                "raw_source": raw,
                "wrapper_source": wrapper
            })
            uid += 1

        for c in node.get_children():
            visit(c)

    visit(tu.cursor)
    return units

def main():
    if len(sys.argv) < 2:
        print("Usage: python extract_blocks.py file.cpp -- [clang args]")
        sys.exit(1)

    if "--" in sys.argv:
        idx = sys.argv.index("--")
        source_file = sys.argv[1]
        clang_args = sys.argv[idx + 1:]
    else:
        source_file = sys.argv[1]
        clang_args = []

    units = extract_units(source_file, clang_args)
    print(json.dumps(units, indent=2))


if __name__ == "__main__":
    main()
