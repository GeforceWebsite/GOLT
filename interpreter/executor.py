# ==========================================
# GOLT EXECUTOR
# Version: 0.6.0
# Parses and runs statements, functions, conditions, and loops.
# ==========================================

import re
from .functions import FunctionManager, ParameterCheckError


class ExecutorError(Exception):
    def __init__(self, message, line_number):
        super().__init__(message)
        self.line_number = line_number


def split_arguments(text):
    """Split comma-separated arguments while respecting nested values and strings."""
    if not text.strip():
        return []
    parts, start, depth, in_string, escaped = [], 0, 0, False, False
    for index, char in enumerate(text):
        if in_string:
            if char == '"' and not escaped:
                in_string = False
            if char == "\\" and not escaped:
                escaped = True
            else:
                escaped = False
            continue
        if char == '"': in_string = True
        elif char in "([{": depth += 1
        elif char in ")]}": depth -= 1
        elif char == "," and depth == 0:
            parts.append(text[start:index].strip())
            start = index + 1
    if in_string or depth != 0:
        raise ValueError("Unclosed string or bracket in argument list!")
    parts.append(text[start:].strip())
    if any(not part for part in parts):
        raise ValueError("Function arguments cannot be empty!")
    return parts


def parse_program(source_code):
    # Join multi-line array and dictionary literals into one logical statement.
    # Keep each statement's original starting line for useful error messages.
    lines = []
    source_line_numbers = []
    pending = ""
    pending_line = 1
    bracket_depth = 0
    in_string = False
    escaped = False
    for original_number, raw_line in enumerate(source_code.splitlines(), start=1):
        stripped = raw_line.strip()
        if not pending and (not stripped or stripped.startswith("--")):
            lines.append(raw_line)
            source_line_numbers.append(original_number)
            continue
        if not pending:
            pending_line = original_number
        # Ignore full-line comments while a multi-line value is being collected.
        if pending and (not stripped or stripped.startswith("--")):
            continue
        pending = (pending + " " + stripped).strip()
        in_string = False
        escaped = False
        bracket_depth = 0
        for char in pending:
            if in_string:
                if char == '"' and not escaped:
                    in_string = False
                if char == "\\" and not escaped:
                    escaped = True
                else:
                    escaped = False
            else:
                if char == '"':
                    in_string = True
                elif char in "[{":
                    bracket_depth += 1
                elif char in "]}":
                    bracket_depth -= 1
        if bracket_depth <= 0 and not in_string:
            lines.append(pending)
            source_line_numbers.append(pending_line)
            pending = ""
    if pending:
        lines.append(pending)
        source_line_numbers.append(pending_line)

    def parse_block(start, allow_functions=False, allow_abort=False):
        nodes, index = [], start
        while index < len(lines):
            line = lines[index].strip()
            number = index + 1
            if not line or line.startswith("--"):
                index += 1
                continue
            if line in ("else", "end", "abort", "term : soft", "term : hard"):
                if line == "abort" and allow_abort:
                    return nodes, index, line
                return nodes, index, line
            if line.startswith("term") and line not in ("term : soft", "term : hard"):
                raise ExecutorError("Use 'term : soft' or 'term : hard'.", number)

            if line.startswith("function "):
                if not allow_functions:
                    raise ExecutorError("Function definitions must be at the top level.", number)
                match = re.fullmatch(r"function\s+([A-Za-z][A-Za-z0-9_]*)\s*\((.*)\)", line)
                if not match:
                    raise ExecutorError("Expected: function name(parameter1, parameter2)", number)
                name, raw_parameters = match.groups()
                if name in {"let", "local", "const", "say", "if", "else", "end", "for", "while", "term", "abort", "ParameterCheck"}:
                    raise ExecutorError(f"'{name}' is a reserved function name.", number)
                parameters = split_arguments(raw_parameters)
                if any(not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", p) for p in parameters):
                    raise ExecutorError("Function parameters must be valid names.", number)
                if len(set(parameters)) != len(parameters):
                    raise ExecutorError("Function parameter names must be unique.", number)
                body, stop, marker = parse_block(index + 1, allow_abort=True)
                abort_body = []
                if marker == "abort":
                    abort_body, end_index, marker = parse_block(stop + 1)
                    if marker != "end":
                        raise ExecutorError("Missing END after function abort section.", number)
                    next_index = end_index + 1
                elif marker == "end":
                    next_index = stop + 1
                else:
                    raise ExecutorError("Missing END for function.", number)
                nodes.append({"type":"function_def", "name":name, "parameters":parameters,
                              "body":body, "abort":abort_body, "line":number})
                index = next_index
                continue

            if line.startswith("if "):
                match = re.fullmatch(r"if\s+(.+?)\s+then", line)
                if not match: raise ExecutorError("Expected: if condition then", number)
                yes, stop, marker = parse_block(index + 1)
                no = []
                if marker == "else":
                    no, end_index, marker = parse_block(stop + 1)
                    if marker != "end": raise ExecutorError("Missing END for IF.", number)
                    index = end_index + 1
                elif marker == "end": index = stop + 1
                else: raise ExecutorError("Missing END for IF.", number)
                nodes.append({"type":"if", "condition":match.group(1), "then":yes, "else":no, "line":number})
                continue

            if line.startswith("for "):
                match = re.fullmatch(r"for\s+([a-z][A-Za-z0-9_]*)\s*=\s*(.+?)\s*,\s*(.+?)\s+do", line)
                if not match: raise ExecutorError("Expected: for i = 1, 5 do", number)
                body, term_mode, term_body, next_index = parse_loop(lines, index + 1, "FOR", number, parse_block)
                nodes.append({"type":"for", "variable":match.group(1), "start":match.group(2),
                              "finish":match.group(3), "body":body, "term_mode":term_mode,
                              "term":term_body, "line":number})
                index = next_index
                continue

            if line.startswith("while"):
                match = re.fullmatch(r"while\s+\((.+)\)", line)
                if not match: raise ExecutorError("Expected: while (condition)", number)
                body, term_mode, term_body, next_index = parse_loop(lines, index + 1, "WHILE", number, parse_block)
                nodes.append({"type":"while", "condition":match.group(1), "body":body,
                              "term_mode":term_mode, "term":term_body, "line":number})
                index = next_index
                continue

            call = re.fullmatch(r"([A-Za-z][A-Za-z0-9_]*)\s*\((.*)\)", line)
            if call and not line.startswith("ParameterCheck("):
                try: args = split_arguments(call.group(2))
                except ValueError as error: raise ExecutorError(str(error), number)
                nodes.append({"type":"function_call", "name":call.group(1), "arguments":args, "line":number})
            else:
                nodes.append({"type":"statement", "code":line, "line":number})
            index += 1
        return nodes, index, None

    def parse_loop(lines_ref, start, loop_name, line_number, block_parser):
        body, stop, marker = block_parser(start)
        mode, term_body = None, []
        if marker in ("term : soft", "term : hard"):
            mode = marker.split(":", 1)[1].strip()
            term_body, end_index, marker = block_parser(stop + 1)
            if marker != "end": raise ExecutorError(f"Missing END for {loop_name} TERM.", line_number)
            return body, mode, term_body, end_index + 1
        if marker != "end": raise ExecutorError(f"Missing END for {loop_name} loop.", line_number)
        return body, mode, term_body, stop + 1

    program, index, marker = parse_block(0, allow_functions=True)
    if marker is not None: raise ExecutorError(f"Unexpected '{marker}'.", source_line_numbers[index])
    names = [node["name"] for node in program if node["type"] == "function_def"]
    if len(names) != len(set(names)): raise ExecutorError("Function names must be unique.", 1)
    return program


def execute_program(program, execute_statement, evaluate_condition, evaluate_value, handle_error):
    manager = FunctionManager()
    try:
        for node in program:
            if node["type"] == "function_def": manager.register(node)
    except ValueError as error:
        handle_error(error, 1)
        return False

    def report(error, line):
        return handle_error(error, line)

    def run_nodes(nodes, scopes, depth=0):
        for node in nodes:
            kind, line = node["type"], node["line"]
            try:
                if kind == "function_def":
                    continue
                if kind == "function_call":
                    manager.invoke(node["name"], node["arguments"], depth,
                                   run_nodes, evaluate_value, scopes)
                elif kind == "statement":
                    execute_statement(node["code"], line, scopes)
                elif kind == "if":
                    condition = evaluate_condition(node["condition"], scopes)
                    run_nodes(node["then"] if condition else node["else"], scopes, depth)
                elif kind == "for":
                    start = evaluate_value(node["start"], scopes)
                    finish = evaluate_value(node["finish"], scopes)
                    if isinstance(start, bool) or isinstance(finish, bool) or not isinstance(start, (int,float)) or not isinstance(finish,(int,float)):
                        raise ValueError("FOR loop endpoints must be numbers!")
                    local = {node["variable"]: start}
                    scopes.append(local)
                    completed = False
                    current = start
                    while current <= finish:
                        local[node["variable"]] = current
                        run_nodes(node["body"], scopes, depth)
                        completed = True
                        current += 1
                    if node["term_mode"] == "hard" or (node["term_mode"] == "soft" and completed):
                        run_nodes(node["term"], scopes, depth)
                    scopes.pop()
                elif kind == "while":
                    local = {}
                    scopes.append(local)
                    completed = False
                    while evaluate_condition(node["condition"], scopes):
                        run_nodes(node["body"], scopes, depth)
                        completed = True
                    if node["term_mode"] == "hard" or (node["term_mode"] == "soft" and completed):
                        run_nodes(node["term"], scopes, depth)
                    scopes.pop()
            except ParameterCheckError:
                # Let the function manager catch this and run its ABORT section.
                raise
            except Exception as error:
                if not report(error, line):
                    return False
        return True

    return run_nodes(program, [])
