#Fit the conversation into a token budget before each API call

import json

CHARS_PER_TOKEN = 3 #code is ~3 chars/token
CLEARED = "[old tool output removed to save space; call the tool again if you need it]"

def estimate_tokens(obj):
    #Rough token count of any JSON-able object
    return len(json.dumps(obj, ensure_ascii=False)) // CHARS_PER_TOKEN + 1

def split_turns(messages):
    """Return (system message, groups). Each group starts at a user message, so an assistant tool_call message and it's tool results are never split"""

    head, groups = messages[:1],[]
    for m in messages[1:]:
        #if user message create a new group
        if m["role"] == "user" or not groups:
            groups.append([m])
        else:
        #if not user message, append to the last group
            groups[-1].append(m)
    return head, groups


def last_user_index(messages):
    """Position of the last user message (where the current turn starts)."""
    for i in range(len(messages) - 1, 0, -1):
        if messages[i]["role"] == "user":
            return i
    return len(messages)


def fit_to_budget(messages, tools, budget, turn_start=None):
    """Return (messages_to_send, estimated_tokens). Doesn't modifies messgaes"""

    """ messages[turn_start:] is the current turn: it is never dropped"""

    head = messages[:1]

    if turn_start is None:
        turn_start = last_user_index(messages)
    turn_start = max(1, turn_start)

    _, old_groups = split_turns(head + messages[1:turn_start])
    current = [dict(m) for m in messages[turn_start:]] #copies, not the originals

    fixed = estimate_tokens(head) + estimate_tokens(tools)
    sizes = [estimate_tokens(g) for g in old_groups]

    def total():
        return fixed + sum(sizes) + estimate_tokens(current)

    while old_groups and total() > budget:
        old_groups.pop(0)
        sizes.pop(0)

    #if still to big: so blank old tool outputs in the current turn,
    #oldest first, keep the newest one: the model is working on it
    tool_positions = [i for i,m in enumerate(current) if m["role"] == "tool"]

    for i in tool_positions[:-1]:
        if total() <= budget:
            break

        current[i]["content"] = CLEARED
    to_send = head + [m for g in old_groups for m in g] + current
    return to_send, total()
