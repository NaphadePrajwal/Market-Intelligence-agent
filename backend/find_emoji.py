"""Scan venv for the magnifying glass emoji that causes cp1252 crashes."""
import os
import sys

target_emoji = '\U0001f50d'  # magnifying glass 🔍

base = r'.venv\Lib\site-packages'
found = []

for root, dirs, files in os.walk(base):
    dirs[:] = [d for d in dirs if d not in ['__pycache__', '.dist-info']]
    for f in files:
        if not f.endswith('.py'):
            continue
        fp = os.path.join(root, f)
        try:
            with open(fp, 'r', encoding='utf-8', errors='replace') as fh:
                content = fh.read()
            if target_emoji in content:
                rel = os.path.relpath(fp, base)
                lines_with = [(i+1, l) for i, l in enumerate(content.split('\n')) if target_emoji in l]
                print(f'FOUND in {rel}:')
                for ln, l in lines_with[:5]:
                    print(f'  L{ln}: {repr(l.strip()[:120])}')
                found.append(rel)
        except Exception:
            pass

if not found:
    print('Emoji not found in any .py file in .venv')
    # Maybe it's coming from the search results themselves
    print('\nChecking all non-ASCII prints in LangChain callback handlers...')
    lc_callbacks = r'.venv\Lib\site-packages\langchain\callbacks'
    for root, dirs, files in os.walk(lc_callbacks):
        for f in files:
            if f.endswith('.py'):
                fp = os.path.join(root, f)
                with open(fp, 'r', encoding='utf-8', errors='replace') as fh:
                    content = fh.read()
                non_ascii_lines = [(i+1, l) for i, l in enumerate(content.split('\n')) 
                                   if any(ord(c) > 127 for c in l)]
                if non_ascii_lines:
                    print(f'\nNon-ASCII in {os.path.relpath(fp, lc_callbacks)}:')
                    for ln, l in non_ascii_lines[:5]:
                        print(f'  L{ln}: {repr(l[:120])}')
else:
    print(f'\nTotal: {len(found)} files with magnifying glass emoji')
print('\nDone.')
