
READ_TOOL = {
    "type" : "function",
    "function" : {
        "name" : "read_file",
        "description" : (
            "Read a file in the workspace, at most 2000 lines per call. "
            "Read only the part you need: to look at a grep match, start a few lines "
            "before it (offset = match line - 5) with a small limit such as 40; do not "
            "start from line 1. A [truncated: ...] note says where the file continues; "
            "read further only if your task needs it."
        ),
        "parameters" : {
            "type" : "object",
            "properties" : {
                "file_name" : {"type" : "string"},
                "offset" : {"type" : "integer", "minimum": 1,
                            "description": "1-based line to start from (default 1)"},
                "limit" : {"type" : "integer", "minimum": 1, "maximum": 2000,
                           "description": "Number of lines to return (default 2000)"},
            },
            "required" : ["file_name"],
            "additionalProperties":False
        }
    }
}

LIST_TOOL = {
    "type" : "function",
    "function" : {
        "name" : "list_dir",
        "description" : (
            "List the files and folders inside one folder, up to 2 levels deep: the "
            "folder itself and the contents of its subfolders. Folders end with '/'. "
            "Paths are relative to the workspace root (e.g. shop/cart.py), so you can "
            "pass them straight to read_file. Hidden items like .git are skipped. "
            "Use it only when you do not know where a file is and the user did not "
            "name it. If the user named a file, like shop/cart.py, call read_file on "
            "that path directly. To find where a function, class or text is, use "
            "grep instead: it searches every folder in one call."
        ),
        "parameters" : {
            "type" : "object",
            "properties" : {
                "path" : {
                    "type" : "string",
                    "description": "Folder relative to the workspace root, e.g. \"shop\". Default: \".\" (the whole workspace)"
                }
            },
            "required" : [],
            "additionalProperties": False
        }
    }
}

WRITE_TOOL = {
    "type" : "function",
        "function" : {
            "name" : "write_file",
             "description" : (
                "Create a new file, or replace a whole existing file that you have "
                "read in this session. To change part of a file, use edit_file."
            ),
            "parameters" : {
                "type" : "object",
                "properties" : {"file_name" :{"type" : "string"}, "text" : {"type" : "string"}},
                "required" : ["file_name", "text"],
                "additionalProperties" : False
            }
        }
}

SHELL_TOOL = {
    "type" : "function",
        "function" : {
            "name" : "run_shell",
            "description" : "Run a shell command in workspace and return its output",
            "parameters" : {
                "type" : "object",
                "properties" : {
                    "command" : {"type":"string"}
                },
                "required" : ["command"],
                "additionalProperties" : False
            }
        }
}

EDIT_TOOL = {
    "type" : "function",
        "function" : {
            "name" : "edit_file",
            "description" : (
                "Replace one piece of text in an existing file with new text. "
                "Copy old exactly from a read_file result, including spaces and "
                "indentation; never copy it from grep output (grep adds file names "
                "and line numbers that are not in the file). Use the fewest lines "
                "that match exactly once, usually 1 to 5; never paste the whole file. "
                "To delete code, use an empty new. To add code at the end of a file, "
                "use the last line as old and repeat it in new, followed by the new code. "
                "On success it returns the changed lines with 4 lines around them, "
                "numbered: that is the file as it is now, so you do not need to read "
                "the file again to check the edit. The numbers are not part of the file. "
                "If old is not found or matches more than once, it returns an error and "
                "changes nothing: read the file again and copy old exactly."
            ),
            "parameters" : {
                "type" : "object",
                "properties" : {
                    "file_name" : {"type" : "string",
                                   "description": "Path relative to the workspace root, e.g. \"shop/cart.py\""},
                    "old" : {"type":"string",
                             "description": "The exact text to replace; must appear exactly once in the file"},
                    "new" : {"type" : "string",
                             "description": "The text to put in its place; empty to delete old"}
                },
                "required" : ["file_name", "old", "new"],
                "additionalProperties" : False
            }
        }
}

TODO_TOOL = {
    "type" : "function",
    "function" : {
        "name" : "todo_write",
"description": (
    "Plan and track multi-step work. When the user asks for a plan, or the task has "
    "three or more steps, call this FIRST, before any other tool. A list written after "
    "the work is done is useless. "
    "Replaces the whole list each time, so include every item. "
    "Mark an item in_progress before you start it, and completed right after you finish it "
    "and check it; do not mark several items completed at once at the end. "
    "Keep exactly one item in_progress while work remains; if none is in_progress, "
    "the first pending item is started for you. "
    "Do not use for a single trivial step."
),
        "parameters": {
  "type": "object",
  "properties": {
    "todos": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "content": {"type": "string"},
          "status": {
            "type": "string",
            "enum": ["pending", "in_progress", "completed", "cancelled"]
          }
        },
        "required": ["content", "status"],
        "additionalProperties": False
      }
    }
  },
  "required": ["todos"],
  "additionalProperties": False
}
}}


GREP_TOOL = {
    "type": "function",
    "function": {
        "name": "grep",
        "description": (
            "Search the text inside files for a pattern (an extended regular expression; "
            "use [0-9], not \\d). It searches file contents only, never file names: to see "
            "which files exist, or to find a file by its name, use list_dir. "
            "Use grep to find where something is defined or used instead of reading whole "
            "files. To find a definition, search \"def name\" or \"class name\" with "
            "file_glob \"*.py\" and context 2: the result often answers 'where is X?' on "
            "its own. Use a specific pattern; a short common word returns many matches. "
            "Each result line looks like path:line:text (context lines use - instead of :); "
            "the path and line number are not part of the file, so never copy them into "
            "edit_file. 'no matches' is a definite answer: the text is not in any searched "
            "file. Do not repeat the search with small variations; try at most one clearly "
            "different pattern, then answer. Gitignored files are skipped. Results are capped."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string",
                            "description": "Regular expression matched against the text inside files, e.g. \"def total\""},
                "path": {"type": "string",
                         "description": "Folder or file to search, relative to the workspace root (default: the whole workspace)"},
                "file_glob": {"type": "string",
                              "description": "Only search files whose names match this, e.g. \"*.py\""},
                "ignore_case": {"type": "boolean"},
                "output": {"type": "string", "enum": ["lines", "files", "count"],
                           "description": "lines (default): the matching lines; files: only the names of files whose CONTENT matches (not a file finder); count: matches per file"},
                "context": {"type": "integer", "minimum": 0, "maximum": 5,
                            "description": "Lines to show before and after each match"}
            },
            "required": ["pattern"],
            "additionalProperties": False,
        },
    },
}