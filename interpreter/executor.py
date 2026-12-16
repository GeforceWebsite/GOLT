
# ==========================================
# GOLT EXECUTOR
# Version: 0.3.0
# Handles conditional execution and code blocks.
# ==========================================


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

    def parse_block(start_index):

        nodes = []
        index = start_index

        # Read lines until the block ends.
        while index < len(lines):

            line = lines[index].strip()
            line_number = index + 1

            # Ignore empty lines and GOLT comments.
            if not line or line.startswith("--"):
                index += 1
                continue

            # Return control to the parent block.
            if line in ("else", "end"):
                return nodes, index, line

            # Detect an IF statement.
            if line == "if" or line.startswith("if "):

                # Make sure the IF statement ends with THEN.
                import re

                match = re.fullmatch(
                    r"if\s+(.+?)\s+then",
                    line
                )

                if not match:
                    raise ExecutorError(
                        "Invalid IF statement. Expected: if condition then",
                        line_number
                    )

                # Save the condition.
                condition = match.group(1)

                # Parse the code inside the IF block.
                then_body, stop_index, stop_word = parse_block(
                    index + 1
                )

                else_body = []

                # Check whether an ELSE block exists.
                if stop_word == "else":

                    else_body, end_index, stop_word = parse_block(
                        stop_index + 1
                    )

                    if stop_word != "end":
                        raise ExecutorError(
                            "Missing END for IF statement.",
                            line_number
                        )

                    next_index = end_index + 1

                # IF without ELSE.
                elif stop_word == "end":

                    next_index = stop_index + 1

                # No END was found.
                else:
                    raise ExecutorError(
                        "Missing END for IF statement.",
                        line_number
                    )

                # Save the complete conditional block.
                nodes.append({
                    "type": "if",
                    "line": line_number,
                    "condition": condition,
                    "then": then_body,
                    "else": else_body
                })

                # Continue after the completed IF block.
                index = next_index

            else:

                # This is a normal GOLT command.
                nodes.append({
                    "type": "statement",
                    "line": line_number,
                    "code": line
                })

                index += 1

        return nodes, index, None

    # Parse the entire program.
    program, index, stop_word = parse_block(0)

    # ELSE and END cannot appear without a matching IF.
    if stop_word is not None:

        raise ExecutorError(
            f"Unexpected '{stop_word}' without a matching IF.",
            index + 1
        )

    return program


# ==========================================
# PROGRAM EXECUTOR
# ==========================================

def execute_program(
    program,
    execute_statement,
    evaluate_condition,
    handle_error
):

    def run_nodes(nodes):

        # Execute each instruction in the current block.
        for node in nodes:

            # ======================================
            # NORMAL COMMAND
            # ======================================

            if node["type"] == "statement":

                try:

                    execute_statement(
                        node["code"],
                        node["line"]
                    )

                except Exception as error:

                    # Let main.py decide whether to pause or stop.
                    should_continue = handle_error(
                        error,
                        node["line"]
                    )

                    if not should_continue:
                        return False

            # ======================================
            # CONDITIONAL BLOCK
            # ======================================

            elif node["type"] == "if":

                try:

                    # Evaluate the IF condition.
                    result = evaluate_condition(
                        node["condition"]
                    )

                    # IF conditions must produce true or false.
                    if not isinstance(result, bool):
                        raise ValueError(
                            "IF condition must evaluate to true or false!"
                        )

                except Exception as error:

                    should_continue = handle_error(
                        error,
                        node["line"]
                    )

                    if not should_continue:
                        return False

                    # Skip this IF block after a failed condition.
                    continue

                # Run only the selected branch.
                if result:

                    success = run_nodes(node["then"])

                else:

                    success = run_nodes(node["else"])

                # Stop if an inner command requested termination.
                if not success:
                    return False

        return True

    # Start executing the program.
    return run_nodes(program)
