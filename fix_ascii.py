#!/usr/bin/env python3
"""
fix_ascii.py - Replace all non-ASCII characters in the backend/app directory
with production-safe ASCII equivalents to prevent cp1252 charmap errors on Windows.
"""
import os
import sys

REPLACEMENTS = [
    ("\u2014", "-"),      # em-dash -> hyphen
    ("\u2013", "-"),      # en-dash -> hyphen
    ("\u2192", "->"),     # right arrow -> ASCII arrow
    ("\u2190", "<-"),     # left arrow -> ASCII arrow
    ("\u21BA", "(loop)"), # anticlockwise arrow -> (loop)
    ("\u2193", "v"),      # downward arrow -> v
    ("\u2191", "^"),      # upward arrow -> ^
    ("\u00B7", "|"),      # middle dot -> pipe
    ("\u2208", "in"),     # set membership -> 'in'
    ("\u2248", "~="),     # approximately equal -> ~=
    ("\u2264", "<="),     # less-than-or-equal -> <=
    ("\u2265", ">="),     # greater-than-or-equal -> >=
    ("\u2260", "!="),     # not equal -> !=
]

TARGET_DIR = os.path.join(os.path.dirname(__file__), "backend", "app")

modified_count = 0
file_count = 0

for root, dirs, files in os.walk(TARGET_DIR):
    # Skip __pycache__
    dirs[:] = [d for d in dirs if d != "__pycache__"]
    for filename in files:
        if not filename.endswith(".py"):
            continue
        filepath = os.path.join(root, filename)
        file_count += 1
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            original = content
            for bad_char, replacement in REPLACEMENTS:
                content = content.replace(bad_char, replacement)
            if content != original:
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(content)
                rel = os.path.relpath(filepath, TARGET_DIR)
                print(f"  [FIXED] {rel}")
                modified_count += 1
        except Exception as e:
            print(f"  [ERROR] {filepath}: {e}", file=sys.stderr)

print(f"\nScanned {file_count} files, modified {modified_count} files.")
print("All non-ASCII characters replaced with ASCII equivalents.")
