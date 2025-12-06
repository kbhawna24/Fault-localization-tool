import clang.cindex
import os
import sys
import json

# ---------------------------------------------------------------------
# 1. Setup libclang (Adjust paths if needed)
# ---------------------------------------------------------------------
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

try_load_clang()

# ---------------------------------------------------------------------
# 2. Metrics Calculator
# ---------------------------------------------------------------------
class ASTMetrics:
    def __init__(self, target_filename):
        self.target_file = os.path.abspath(target_filename)
        
        # --- Counters ---
        self.node_count = 0
        self.max_depth = 0
        self.max_param_length = 0
        self.unique_elements = set() 
        self.total_children_count = 0
        self.nodes_with_children = 0
        self.cyclomatic_complexity = 1
        
        # Syntax Counters
        self.cnt_if = 0
        self.cnt_binary = 0
        self.cnt_method_call = 0
        self.cnt_assignment = 0
        self.cnt_return = 0
        
        # Semantic Counters
        self.cnt_while = 0
        self.cnt_for = 0
        self.cnt_if_else = 0 

    def get_binary_type(self, node):
        try:
            tokens = list(node.get_tokens())
            for t in tokens:
                if t.spelling in ["=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>="]:
                    return "ASSIGNMENT"
        except:
            pass
        return "BINARY_OP"

    def traverse(self, node, depth=0):
        if node.location.file:
            if os.path.abspath(node.location.file.name) != self.target_file:
                return

        # 1. General Node Stats
        self.node_count += 1
        
        identifier = node.spelling
        if not identifier:
            identifier = str(node.kind)
        self.unique_elements.add(identifier)

        if depth > self.max_depth:
            self.max_depth = depth

        # 2. Branching Factor Stats
        children = list(node.get_children())
        if children:
            self.total_children_count += len(children)
            self.nodes_with_children += 1

        # 3. Max Parameter Length
        if node.kind in [clang.cindex.CursorKind.FUNCTION_DECL, 
                         clang.cindex.CursorKind.CXX_METHOD]:
            params = [c for c in children if c.kind == clang.cindex.CursorKind.PARM_DECL]
            if len(params) > self.max_param_length:
                self.max_param_length = len(params)

        # 4. Syntax & Semantic Logic
        k = node.kind
        
        if k == clang.cindex.CursorKind.IF_STMT:
            self.cnt_if += 1
            self.cyclomatic_complexity += 1
            if len(children) >= 3:
                self.cnt_if_else += 1
        
        elif k == clang.cindex.CursorKind.WHILE_STMT:
            self.cnt_while += 1
            self.cyclomatic_complexity += 1
        elif k == clang.cindex.CursorKind.FOR_STMT:
            self.cnt_for += 1
            self.cyclomatic_complexity += 1
        elif k in [clang.cindex.CursorKind.DO_STMT, clang.cindex.CursorKind.CASE_STMT]:
            self.cyclomatic_complexity += 1

        elif k == clang.cindex.CursorKind.BINARY_OPERATOR:
            op_type = self.get_binary_type(node)
            if op_type == "ASSIGNMENT":
                self.cnt_assignment += 1
            else:
                self.cnt_binary += 1
        
        elif k == clang.cindex.CursorKind.CALL_EXPR:
            self.cnt_method_call += 1
            
        elif k == clang.cindex.CursorKind.RETURN_STMT:
            self.cnt_return += 1

        for c in children:
            self.traverse(c, depth + 1)

    def get_data(self):
        # 1. Calculate Derived Metrics
        avg_branching = 0.0
        if self.nodes_with_children > 0:
            avg_branching = self.total_children_count / self.nodes_with_children
            
        repetition_rate = 0.0
        if self.node_count > 0:
            repetition_rate = 1.0 - (len(self.unique_elements) / self.node_count)
            
        pure_if = self.cnt_if - self.cnt_if_else

        # 2. Calculate Raw Score (14 Metrics)
        raw_score = 0
        if avg_branching > 1.59: raw_score += 1
        if self.cyclomatic_complexity > 4: raw_score += 1
        if self.max_depth > 13: raw_score += 1
        if self.node_count > 11.65: raw_score += 1
        if self.max_param_length > 3: raw_score += 1
        if repetition_rate > 0.85: raw_score += 1
        if self.cnt_if > 2: raw_score += 1
        if self.cnt_binary > 9: raw_score += 1
        if self.cnt_method_call > 1: raw_score += 1
        if self.cnt_assignment > 3: raw_score += 1
        if pure_if > 1: raw_score += 1
        if self.cnt_if_else > 1: raw_score += 1
        if self.cnt_while > 0: raw_score += 1
        if self.cnt_for > 2: raw_score += 1

        # 3. Final Normalized Score
        final_score = raw_score / 14.0

        # 4. Construct Dictionary WITHOUT the Score
        metrics_dict = {
            "Structural metrics": {
                "Branching factor (Average)": round(avg_branching, 3),
                "Cyclomatic complexity": self.cyclomatic_complexity,
                "treeDepth": self.max_depth,
                "no of nodes": self.node_count,
                "maxParameter List length": self.max_param_length,
                "node repetition rate": round(repetition_rate, 3)
            },
            "syntax metrics": {
                "no of if statements": self.cnt_if,
                "no of binary operation": self.cnt_binary,
                "no of method invocation": self.cnt_method_call,
                "no of assignment": self.cnt_assignment,
                "no of return statement": self.cnt_return
            },
            "semantic metrics": {
                "if true (Pure If)": pure_if,
                "if-else": self.cnt_if_else,
                "while loops": self.cnt_while,
                "for loops": self.cnt_for
            }
        }
        
        return round(final_score, 3), metrics_dict

# ---------------------------------------------------------------------
# 3. Main
# ---------------------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python generate_ast_metrics.py <cpp_file>")
        sys.exit(1)
    
    filename = sys.argv[1]
    
    if not os.path.exists(filename):
        print(f"Error: File '{filename}' not found.")
        sys.exit(1)

    index = clang.cindex.Index.create()
    tu = index.parse(filename, args=["-std=c++17"])
    
    metrics = ASTMetrics(filename)
    metrics.traverse(tu.cursor)
    score, info = metrics.get_data()
    result = {
        "ast_badness_score": score,
        "ast_metrics": info
    }
    print(json.dumps(result, indent=2))
    
    # Print Metrics Dict Separately
    #print(json.dumps(info, indent=2))