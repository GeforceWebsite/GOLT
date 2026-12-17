# ==========================================
# GOLT EXECUTOR
# Version: 0.5.0
# Handles IF blocks, FOR and WHILE loops, TERM sections, and functions.
# ==========================================

import re


# Error used when GOLT has invalid block structure.
class ExecutorError(Exception):

    def __init__(self, message, line_number):
        super().__init__(message)

        # Remember which GOLT line caused the problem.
        self.line_number = line_number


# ==========================================
# BLOCK PARSER
# ==========================================

def parse_program(source_code):

    # Split the program into individual lines.
    lines = source_code.splitlines()

    def parse_loop_sections(start_index, loop_name, line_number):

        # Read the loop body until TERM or END.
        loop_body, stop_index, stop_word = parse_block(start_index)
        term_mode = None
        term_body = []

        # Parse the optional TERM section.
        if stop_word in ("term : soft", "term : hard"):
            term_mode = stop_word.split(":", 1)[1].strip()
            term_body, term_end_index, stop_word = parse_block(stop_index + 1)

            if stop_word != "end":
                raise ExecutorError(
                    f"Missing END for {loop_name} loop TERM section.",
                    line_number
                )

            next_index = term_end_index + 1

        elif stop_word == "end":
            next_index = stop_index + 1

        else:
            raise ExecutorError(
                f"Missing END for {loop_name} loop.",
                line_number
            )

        return loop_body, term_mode, term_body, next_index

    def parse_block(start_index, allow_functions=False):

        nodes = []
        index = start_index

        # Read lines until the current block ends.
        while index < len(lines):

            line = lines[index].strip()
            line_number = index + 1

            # Ignore empty lines and GOLT comments.
            if not line or line.startswith("--"):
                index += 1
                continue

            # These markers are handled by the block that opened them.
            if line in ("else", "end", "term : soft", "term : hard"):
                return nodes, index, line

            # Reject misspelled or unsupported TERM modes.
            if line == "term" or line.startswith("term "):
                raise ExecutorError(
                    "Invalid TERM section. Use 'term : soft' or 'term : hard'.",
                    line_number
                )

            # ======================================
            # FUNCTION DEFINITION
            # ======================================

            if line == "function" or line.startswith("function "):

                # Functions are declared only at the top level.
                if not allow_functions:
                    raise ExecutorError(
                        "FUNCTION definitions must be at the top level.",
                        line_number
                    )

                # Version 0.5.0 supports empty parameter lists only.
                match = re.fullmatch(
                    r"function\s+([a-z][A-Za-z0-9_]*)\(\)",
                    line
                )

                if not match:
                    raise ExecutorError(
                        "Invalid FUNCTION. Expected: function greet()",
                        line_number
                    )

                function_name = match.group(1)
                reserved_names = {
                    "let", "local", "const", "say", "true", "false",
                    "system", "not", "and", "or", "then", "if",
                    "else", "end", "for", "do", "term", "soft",
                    "hard", "while", "function"
                }
                if function_name in reserved_names:
                    raise ExecutorError(
                        f"'{function_name}' is a reserved word.",
                        line_number
                    )

                function_body, end_index, stop_word = parse_block(index + 1)
                if stop_word != "end":
                    raise ExecutorError(
                        "Missing END for FUNCTION.",
                        line_number
                    )

                nodes.append({
                    "type": "function_def",
                    "name": function_name,
                    "line": line_number,
                    "body": function_body
                })
                index = end_index + 1

            # ======================================
            # IF STATEMENT
            # ======================================

            elif line == "if" or line.startswith("if "):

                match = re.fullmatch(r"if\s+(.+?)\s+then", line)

                if not match:
                    raise ExecutorError(
                        "Invalid IF statement. Expected: if condition then",
                        line_number
                    )

                condition = match.group(1)
                then_body, stop_index, stop_word = parse_block(index + 1)
                else_body = []

                # Parse the optional ELSE block.
                if stop_word == "else":
                    else_body, end_index, stop_word = parse_block(stop_index + 1)

                    if stop_word != "end":
                        raise ExecutorError(
                            "Missing END for IF statement.",
                            line_number
                        )

                    next_index = end_index + 1

                elif stop_word == "end":
                    next_index = stop_index + 1

                else:
                    raise ExecutorError(
                        "Missing END for IF statement.",
                        line_number
                    )

                nodes.append({
                    "type": "if",
                    "line": line_number,
                    "condition": condition,
                    "then": then_body,
                    "else": else_body
                })

                index = next_index

            # ======================================
            # FOR LOOP
            # ======================================

            elif line == "for" or line.startswith("for "):

                # The only supported form is: for i = 1, 5 do
                match = re.fullmatch(
                    r"for\s+([a-z][A-Za-z0-9_]*)\s*=\s*(.+?)\s*,\s*(.+?)\s+do",
                    line
                )

                if not match:
                    raise ExecutorError(
                        "Invalid FOR loop. Expected: for i = 1, 5 do",
                        line_number
                    )

                variable_name = match.group(1)
                start_expression = match.group(2)
                end_expression = match.group(3)

                # Reserved words cannot be used as loop-variable names.
                reserved_names = {
                    "let", "local", "const", "say", "true", "false",
                    "system", "not", "and", "or", "then", "if",
                    "else", "end", "for", "do", "term", "soft",
                    "hard", "while"
                }
                if variable_name in reserved_names:
                    raise ExecutorError(
                        f"'{variable_name}' is a reserved word and cannot be a loop variable.",
                        line_number
                    )

                loop_body, term_mode, term_body, next_index = parse_loop_sections(
                    index + 1,
                    "FOR",
                    line_number
                )

                nodes.append({
                    "type": "for",
                    "line": line_number,
                    "variable": variable_name,
                    "start": start_expression,
                    "end": end_expression,
                    "body": loop_body,
                    "term_mode": term_mode,
                    "term": term_body
                })

                index = next_index

            # ======================================
            # WHILE LOOP
            # ======================================

            elif line == "while" or line.startswith("while"):

                # The only supported form is: while (condition)
                match = re.fullmatch(r"while\s+\((.+)\)", line)

                if not match:
                    raise ExecutorError(
                        "Invalid WHILE loop. Expected: while (condition)",
                        line_number
                    )

                condition = match.group(1).strip()

                if not condition:
                    raise ExecutorError(
                        "WHILE loop condition cannot be empty.",
                        line_number
                    )

                loop_body, term_mode, term_body, next_index = parse_loop_sections(
                    index + 1,
                    "WHILE",
                    line_number
                )

                nodes.append({
                    "type": "while",
                    "line": line_number,
                    "condition": condition,
                    "body": loop_body,
                    "term_mode": term_mode,
                    "term": term_body
                })

                index = next_index

            # ======================================
            # FUNCTION CALL
            # ======================================

            else:

                # Function calls have one strict form: functionName()
                call_match = re.fullmatch(
                    r"([a-z][A-Za-z0-9_]*)\(\)",
                    line
                )

                if call_match:
                    function_name = call_match.group(1)
                    if function_name in {
                        "let", "local", "const", "say", "true", "false",
                        "system", "not", "and", "or", "then", "if",
                        "else", "end", "for", "do", "term", "soft",
                        "hard", "while", "function"
                    }:
                        raise ExecutorError(
                            f"'{function_name}' is a reserved word.",
                            line_number
                        )
                    nodes.append({
                        "type": "function_call",
                        "name": function_name,
                        "line": line_number
                    })
                else:
                    # This is a normal GOLT command.
                    nodes.append({
                        "type": "statement",
                        "line": line_number,
                        "code": line
                    })

                index += 1

        return nodes, index, None

    # Parse the complete GOLT program.
    program, index, stop_word = parse_block(0, allow_functions=True)

    # Block-ending words cannot appear without a matching block.
    if stop_word is not None:
        raise ExecutorError(
            f"Unexpected '{stop_word}' without a matching block.",
            index + 1
        )

    # Function names must be unique within a GOLT program.
    function_names = set()
    for node in program:
        if node["type"] == "function_def":
            if node["name"] in function_names:
                raise ExecutorError(
                    f"Function '{node['name']}' is already defined.",
                    node["line"]
                )
            function_names.add(node["name"])

    return program


# ==========================================
# PROGRAM EXECUTOR
# ==========================================

def execute_program(
    program,
    execute_statement,
    evaluate_condition,
    evaluate_value,
    handle_error
):

    # Register every top-level function before running ordinary statements.
    # This means a function may be called before its definition appears.
    functions = {
        node["name"]: node
        for node in program
        if node["type"] == "function_def"
    }

    def report_error(error, line_number):
        # Let main.py decide whether execution should continue.
        return handle_error(error, line_number)

    def is_number(value):
        # bool is a subclass of int in Python, so reject it explicitly.
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    def run_term(node, local_scopes, completed_iteration, call_depth):

        # A TERM section runs only after normal loop completion.
        # HARD also runs when a loop completes zero iterations.
        should_run_term = (
            node["term_mode"] == "hard"
            or (node["term_mode"] == "soft" and completed_iteration)
        )

        if should_run_term:
            return run_nodes(node["term"], local_scopes, call_depth)

        return True

    def run_nodes(nodes, local_scopes, call_depth=0):

        # Execute each instruction in the current block.
        for node in nodes:

            # ======================================
            # FUNCTION DEFINITIONS
            # ======================================

            if node["type"] == "function_def":
                # Definitions are stored in the function table above.
                # They do not execute until called.
                continue

            # ======================================
            # FUNCTION CALLS
            # ======================================

            elif node["type"] == "function_call":
                function = functions.get(node["name"])

                if function is None:
                    if not report_error(
                        ValueError(
                            f"Function '{node['name']}' is not defined."
                        ),
                        node["line"]
                    ):
                        return False
                    continue

                # Limit recursion to avoid crashing Python with endless calls.
                if call_depth >= 100:
                    if not report_error(
                        ValueError("Maximum function call depth reached."),
                        node["line"]
                    ):
                        return False
                    continue

                # Each call gets a fresh private local scope.
                function_scope = {}
                if not run_nodes(
                    function["body"],
                    [function_scope],
                    call_depth + 1
                ):
                    return False

            # ======================================
            # NORMAL COMMAND
            # ======================================

            elif node["type"] == "statement":
                try:
                    execute_statement(
                        node["code"],
                        node["line"],
                        local_scopes
                    )

                except Exception as error:
                    if not report_error(error, node["line"]):
                        return False

            # ======================================
            # CONDITIONAL BLOCK
            # ======================================

            elif node["type"] == "if":
                try:
                    result = evaluate_condition(
                        node["condition"],
                        local_scopes
                    )

                    if not isinstance(result, bool):
                        raise ValueError(
                            "IF condition must evaluate to true or false!"
                        )

                except Exception as error:
                    if not report_error(error, node["line"]):
                        return False
                    continue

                # Run only the selected branch.
                selected_body = node["then"] if result else node["else"]

                if not run_nodes(selected_body, local_scopes, call_depth):
                    return False

            # ======================================
            # FOR LOOP
            # ======================================

            elif node["type"] == "for":
                try:
                    # Calculate both endpoints before creating the loop scope.
                    start_value = evaluate_value(node["start"], local_scopes)
                    end_value = evaluate_value(node["end"], local_scopes)

                    if not is_number(start_value) or not is_number(end_value):
                        raise ValueError(
                            "FOR loop endpoints must be numbers!"
                        )

                except Exception as error:
                    if not report_error(error, node["line"]):
                        return False
                    continue

                # Each FOR loop gets its own local scope.
                # The loop counter is stored in that scope too.
                loop_scope = {node["variable"]: start_value}
                local_scopes.append(loop_scope)
                completed_iteration = False
                current_value = start_value
                loop_completed_normally = True

                # Count upward by 1 and include the ending value.
                while current_value <= end_value:

                    loop_scope[node["variable"]] = current_value

                    if not run_nodes(node["body"], local_scopes, call_depth):
                        local_scopes.pop()
                        return False

                    completed_iteration = True
                    next_value = current_value + 1

                    # Stop a loop that cannot make numeric progress.
                    # This can happen with extremely large floating-point values.
                    if next_value <= current_value:
                        error = ValueError(
                            "FOR loop counter cannot increase any further!"
                        )
                        if not report_error(error, node["line"]):
                            local_scopes.pop()
                            return False
                        loop_completed_normally = False
                        break

                    current_value = next_value

                # Run TERM before removing the loop's local scope.
                if loop_completed_normally:
                    if not run_term(node, local_scopes, completed_iteration, call_depth):
                        local_scopes.pop()
                        return False

                # Remove loop locals after the body and TERM are finished.
                local_scopes.pop()

            # ======================================
            # WHILE LOOP
            # ======================================

            elif node["type"] == "while":

                # Each WHILE loop gets its own local scope.
                # Local variables declared in the body remain available to TERM.
                loop_scope = {}
                local_scopes.append(loop_scope)
                completed_iteration = False
                loop_completed_normally = False

                while True:
                    try:
                        # Re-check the condition before every iteration.
                        condition_result = evaluate_condition(
                            node["condition"],
                            local_scopes
                        )

                        if not isinstance(condition_result, bool):
                            raise ValueError(
                                "WHILE condition must evaluate to true or false!"
                            )

                    except Exception as error:
                        # An invalid condition is an error, not normal completion.
                        # If the user chooses to continue, skip the rest of this loop.
                        if not report_error(error, node["line"]):
                            local_scopes.pop()
                            return False
                        break

                    # A false condition means the loop finished normally.
                    if not condition_result:
                        loop_completed_normally = True
                        break

                    # Execute one complete loop iteration.
                    if not run_nodes(node["body"], local_scopes, call_depth):
                        local_scopes.pop()
                        return False

                    completed_iteration = True

                # TERM runs after normal completion, using the loop's local scope.
                # HARD also runs when the condition was false at the beginning.
                if loop_completed_normally:
                    if not run_term(node, local_scopes, completed_iteration, call_depth):
                        local_scopes.pop()
                        return False

                # Remove loop locals after the body and TERM are finished.
                local_scopes.pop()

        return True

    # Start execution with no active local scopes.
    return run_nodes(program, [])
