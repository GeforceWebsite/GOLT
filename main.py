# ==========================================
# GOLT LANGUAGE
# Version: 0.5.0
# Features:
# - Variables and constants
# - Mathematical expressions
# - Logic and conditionals
# - FOR and WHILE loops
# - Loop-local variables
# - TERM sections
# ==========================================

from pathlib import Path
from interpreter.parser import evaluate_expression, ExpressionError
from interpreter.executor import (
    parse_program,
    execute_program,
    ExecutorError
)
import sys
import json
import re


# ==========================================
# GOLT ERROR TYPE
# ==========================================

class GoltError(Exception):
    pass


# ==========================================
# GLOBAL VARIABLES AND CONSTANTS
# ==========================================

variables = {}
constants = {}

system = {
    "ERROR_MODE": "stop",
    "VERSION": "0.5.0",
    "DEBUG": False
}


# ==========================================
# NAME CHECKING
# ==========================================

def check_name(name, is_constant=False):

    # Constants start with an uppercase letter.
    if is_constant:
        pattern = r"[A-Z][A-Za-z0-9_]*"

    # Variables and local variables start with a lowercase letter.
    else:
        pattern = r"[a-z][A-Za-z0-9_]*"

    if not re.fullmatch(pattern, name):
        if is_constant:
            raise GoltError(
                f"Constant '{name}' must start with an uppercase letter!"
            )
        raise GoltError(
            f"Variable '{name}' must start with a lowercase letter!"
        )

    # These words have special meanings in GOLT and cannot be names.
    reserved = {
        "let", "local", "const", "say", "true", "false", "system",
        "not", "and", "or", "then", "if", "else", "end",
        "for", "do", "term", "soft", "hard", "while", "function"
    }

    if name in reserved:
        raise GoltError(f"'{name}' is a reserved word!")


# ==========================================
# VARIABLE SCOPE HELPERS
# ==========================================

def combine_variables(local_scopes=None):

    # Start with global variables.
    visible_variables = dict(variables)

    # Inner scopes are added last, so they take priority over outer scopes.
    for scope in (local_scopes or []):
        visible_variables.update(scope)

    return visible_variables


def find_local_scope(name, local_scopes):

    # Search from the innermost loop outward.
    for scope in reversed(local_scopes or []):
        if name in scope:
            return scope

    return None


# ==========================================
# VALUE READER
# ==========================================

def get_value(value, local_scopes=None):

    value = value.strip()

    if not value:
        raise GoltError("Missing value!")

    # Read strings using JSON's string reader.
    if value.startswith('"') or value.endswith('"'):
        try:
            result = json.loads(value)

            if not isinstance(result, str):
                raise GoltError("Invalid string!")

            return result

        except json.JSONDecodeError:
            raise GoltError(
                "Invalid string or missing quotation mark!"
            )

    # Expressions can use global variables, loop counters, and local variables.
    try:
        return evaluate_expression(
            value,
            combine_variables(local_scopes),
            constants,
            system
        )

    except ExpressionError as error:
        raise GoltError(str(error))


# ==========================================
# RUNTIME ERROR HANDLER
# ==========================================

def handle_runtime_error(error, line_number):

    print(f"GOLT ERROR on line {line_number}: {error}")

    # STOP MODE ends the program after an error.
    if system["ERROR_MODE"] == "stop":
        print("GOLT execution stopped.")
        return False

    # PAUSE MODE lets the user decide whether to continue.
    if system["ERROR_MODE"] == "pause":
        print("\nGOLT execution paused.")
        action = input(
            "Press ENTER to continue, or type STOP to end: "
        )

        if action.strip().lower() == "stop":
            print("GOLT execution stopped.")
            return False

        return True

    print("GOLT execution stopped.")
    return False


# ==========================================
# EXECUTE ONE GOLT COMMAND
# ==========================================

def execute_statement(line, line_number, local_scopes=None):

    local_scopes = local_scopes or []

    # ======================================
    # SAY COMMAND
    # ======================================

    if line.startswith("say "):
        message = line[4:].strip()
        print(
            f"[GOLT Line {line_number}] {get_value(message, local_scopes)}"
        )

    # ======================================
    # LOCAL VARIABLE DECLARATION
    # ======================================

    elif line.startswith("local "):

        if not local_scopes:
            raise GoltError(
                "LOCAL variables can only be declared inside a loop or function!"
            )

        declaration = line[6:].split("=", 1)
        if len(declaration) != 2:
            raise GoltError(
                "Invalid LOCAL command. Expected: local variableName = value"
            )

        name = declaration[0].strip()
        value = declaration[1].strip()
        check_name(name, is_constant=False)

        if name in constants:
            raise GoltError(
                f"Cannot use the name of constant '{name}'!"
            )

        # LOCAL creates or resets a variable in the current loop scope.
        # Repeating the declaration on later iterations resets its value.
        new_value = get_value(value, local_scopes)
        local_scopes[-1][name] = new_value

    # ======================================
    # LET COMMAND
    # ======================================

    elif line.startswith("let "):

        declaration = line[4:].split("=", 1)
        if len(declaration) != 2:
            raise GoltError("Invalid LET command!")

        name = declaration[0].strip()
        value = declaration[1].strip()

        # System properties are changed through the lowercase system namespace.
        if name.startswith("system."):
            parts = name.split(".")

            if len(parts) != 2 or not parts[1]:
                raise GoltError("Invalid system property!")

            if parts[0] != "system":
                raise GoltError("Unknown namespace!")

            property_name = parts[1]
            if property_name not in system:
                raise GoltError(
                    f"Unknown system property '{property_name}'!"
                )

            new_value = get_value(value, local_scopes)

            if property_name == "ERROR_MODE" and new_value not in ("stop", "pause"):
                raise GoltError(
                    "ERROR_MODE must be 'stop' or 'pause'!"
                )

            system[property_name] = new_value

        else:
            check_name(name, is_constant=False)

            if name in constants:
                raise GoltError(
                    f"Cannot change constant '{name}'!"
                )

            # LET changes the nearest existing local, if one exists.
            # Otherwise it creates or changes a global variable.
            target_scope = find_local_scope(name, local_scopes)
            new_value = get_value(value, local_scopes)

            if target_scope is not None:
                target_scope[name] = new_value
            else:
                variables[name] = new_value

    # ======================================
    # CONST COMMAND
    # ======================================

    elif line.startswith("const "):

        declaration = line[6:].split("=", 1)
        if len(declaration) != 2:
            raise GoltError("Invalid CONST statement!")

        name = declaration[0].strip()
        value = declaration[1].strip()
        check_name(name, is_constant=True)

        if name in variables or name in constants:
            raise GoltError(
                f"'{name}' already exists!"
            )

        constants[name] = get_value(value, local_scopes)

    else:
        raise GoltError(f"Unknown command: {line}")


# ==========================================
# EVALUATE AN IF CONDITION
# ==========================================

def evaluate_condition(condition, local_scopes=None):

    result = get_value(condition, local_scopes)

    if not isinstance(result, bool):
        raise GoltError(
            "IF condition must evaluate to true or false!"
        )

    return result


# ==========================================
# GOLT FILE RUNNER
# ==========================================

def run_golt_file(file_path):

    file_path = Path(file_path)

    if not file_path.exists():
        print("GOLT ERROR: File not found!")
        return

    source_code = file_path.read_text(encoding="utf-8")

    # Parse the whole program before executing any commands.
    try:
        program = parse_program(source_code)

    except ExecutorError as error:
        print(
            f"GOLT ERROR on line {error.line_number}: {error}"
        )
        print("GOLT execution stopped.")
        return

    # Execute the parsed program.
    execute_program(
        program,
        execute_statement,
        evaluate_condition,
        get_value,
        handle_runtime_error
    )


# ==========================================
# MAIN ENTRY POINT
# ==========================================

def main():

    if len(sys.argv) != 2:
        print("GOLT 0.5.0")
        print("Usage: python main.py programs/hello.golt")
        return

    run_golt_file(Path(sys.argv[1]))


if __name__ == "__main__":
    main()
