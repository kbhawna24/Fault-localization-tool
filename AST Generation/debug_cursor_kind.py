import clang.cindex
import sys
import os

# Copying the loading logic from the main script to ensure environment matches
import platform
import ctypes.util

def try_load_clang():
    if clang.cindex.Config.library_file:
        return

    lib_name = "clang"
    if platform.system() == "Windows":
        lib_name = "libclang"
    
    path = ctypes.util.find_library(lib_name)
    if path:
         if os.path.exists(path):
             clang.cindex.Config.set_library_file(path)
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
            clang.cindex.Config.set_library_file(p)
            return

try:
    try_load_clang()
    print(f"Libclang loaded from: {clang.cindex.Config.library_file}")
    
    print("Checking CursorKind attributes:")
    if hasattr(clang.cindex.CursorKind, 'FUNCTION_DECL'):
        print("FUNCTION_DECL exists!")
    else:
        print("FUNCTION_DECL misses!")
        
    if hasattr(clang.cindex.CursorKind, 'CXX_METHOD'):
        print("CXX_METHOD exists!")
    else:
        print("CXX_METHOD misses!")

    # Print all just in case
    # print(dir(clang.cindex.CursorKind))
    
except Exception as e:
    print(f"Error: {e}")
