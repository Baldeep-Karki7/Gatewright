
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
        "description" : "List all the files present in the workspace. if the file name is already given in the prompt, dont use list_dir in the beginning unless absolutely necessary",
        "parameters" : {
            "type" : "object",
            "properties" : {"path" : {"type" : "string", "description": "Directory path relative to workspace (use \".\" for root)"}},
            "required" : ["path"],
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
            "description" : "Edit an already existing file. Use the fewest lines that match exactly once, usually 1 to 5. Never paste the whole file. To add code at the end, use the last line of the file as old and include it again in new, followed by the new code",
            "parameters" : {
                "type" : "object",
                "properties" : {
                    "file_name" : {"type" : "string"},
                    "old" : {"type":"string"},
                    "new" : {"type" : "string"}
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
            "Plan and track multi-step work. Replaces the whole list each time, so "
            "include every item. Keep exactly one item in_progress while work remains; "
            "if none is in_progress, the first pending item is started for you. "
            "Mark an item completed only after the work and its check are done. "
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
            "Search file contents in the workspace with an extended regular expression "
            "(use [0-9], not \\d). Use it instead of reading whole files to find where "
            "something is defined or used. To find a definition, search \"def name\" or "
            "\"class name\" with file_glob \"*.py\" and context 2: the result usually "
            "answers 'where is X?' on its own, with no read_file needed. Use a specific "
            "pattern; broad ones like a single short word return many matches. "
            "Gitignored files are skipped. Results are capped."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string",
                            "description": "Regular expression, e.g. \"def func\""},
                "path": {"type": "string",
                         "description": "Folder or file to search (default: the whole workspace)"},
                "file_glob": {"type": "string",
                              "description": "Only files matching this, e.g. \"*.py\""},
                "ignore_case": {"type": "boolean"},
                "output": {"type": "string", "enum": ["lines", "files", "count"],
                           "description": "lines (default), files, or count"},
                "context": {"type": "integer", "minimum": 0, "maximum": 5, "description": "Lines to show before and after each match"}
            },
            "required": ["pattern"],
            "additionalProperties": False,
        },
    },
}