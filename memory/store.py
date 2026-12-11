# after each session, summarize the memory and add it to memory.md
import os

# MEMORY_MD_DIR = os.path.join(DATA_DIR, "memory", "MEMORY.MD")

HEADING = "# Project memory"

def load_facts(memory_path, max_facts = 30, max_length = 200):
    #load the memory.md file if it exists
    #load only 30 facts and 200 chars of each fact

    if not os.path.exists(memory_path):
        return []

    with open(memory_path, "r", encoding="utf-8") as file:
        content = file.read()
    content = content.splitlines()
    stripped = [c[2:] for c in content if c.startswith("- ")]
    cut = [c[:max_length] for c in stripped if c]

    return cut[:max_facts]


def clean_fact(fact):
    """One line, no extra spaces: a newline inside a fact would split it into two on reload."""
    return " ".join(str(fact).split())


def save_facts(facts, path):
    """Write the facts to MEMORY.md as '- fact' lines under a heading.

    Empty facts and exact duplicates are dropped. The file is written to a
    temporary file first and then renamed, so a crash never leaves half a file:
    MEMORY.md is always either the old version or the new one.
    """
    cleaned = [clean_fact(f) for f in facts]
    cleaned = list(dict.fromkeys(f for f in cleaned if f))      # drop empties and duplicates, keep order

    text = "\n".join([HEADING, ""] + [f"- {f}" for f in cleaned]) + "\n"

    os.makedirs(os.path.dirname(path), exist_ok=True)           # memory/ doesn't exist on the first save
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)                                       # atomic: old file or new file, never half
    return cleaned
    
