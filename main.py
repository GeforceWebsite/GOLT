
# =====
# GOLT language
# V : 0.3.0
# Features:
# - Variables
# - Mathematical expressions
# - Error handling
# =====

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


# =====
# Mini error-handler
# =====

class GoltError(Exception):
    pass


# =====
# Hosts variables and constants
# =====

variables = {}
constants = {}

system = {
    "ERROR_MODE": "stop",
    "VERSION": "0.2.1",
    "DEBUG": False
}



# =====
# Value service
# =====

def check_name(name, is_constant=False):

    # Constants must start with an uppercase letter.
    if is_constant:
        pattern = r"[A-Z][A-Za-z0-9_]*"

    # Variables must start with a lowercase letter or underscore.
    else:
        pattern = r"[a-z_][A-Za-z0-9_]*"

    # Check whether the name follows the naming rules.
    if not re.fullmatch(pattern, name):
        if is_constant:
            raise GoltError(
                f"Constant '{name}' must start with a capital letter!"
            )
        else:
            raise GoltError(
                f"Variable '{name}' must start with a lowercase letter!"
            )

    # Reserved words cannot be used as names.
    reserved = {"let", "const", "say", "true", "false", "system",
        "not", "and", "or", "then", "if", "else", "end"       
    }

    if name in reserved:
        raise GoltError(f"'{name}' is a reserved word!")


def get_value(value):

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

    # Read numbers, booleans, variables,
    # constants and mathematical expressions.
    try:

        return evaluate_expression(
            value,
            variables,
            constants,
            system
        )

    except ExpressionError as error:

        raise GoltError(str(error))



# =====
# GOLT interpreter
# =====

# ==========================================
# RUNTIME ERROR HANDLER
# ==========================================

def handle_runtime_error(error, line_number):

    # Show the error and its GOLT source line.
    print(
        f"GOLT ERROR on line {line_number}: {error}"
    )

    # STOP MODE
    if system["ERROR_MODE"] == "stop":

        print("GOLT execution stopped.")
        return False

    # PAUSE MODE
    elif system["ERROR_MODE"] == "pause":

        print("\nGOLT execution paused.")

        action = input(
            "Press ENTER to continue, or type STOP to end: "
        )

        if action.strip().lower() == "stop":

            print("GOLT execution stopped.")
            return False

        return True

    # Unknown error mode.
    print("GOLT execution stopped.")
    return False


# ==========================================
# EXECUTE ONE GOLT COMMAND
# ==========================================

def execute_statement(line, line_number):

    # ======================================
    # SAY COMMAND
    # ======================================

    if line.startswith("say "):

        message = line[4:].strip()

        # Resolve and print the value.
        print(
            f"[GOLT Line {line_number}] {get_value(message)}"
        )

    # ======================================
    # LET COMMAND
    # ======================================

    elif line.startswith("let "):

        # Separate the variable name and value.
        declaration = line[4:].split("=", 1)

        if len(declaration) != 2:
            raise GoltError("Invalid let command!")

        name = declaration[0].strip()
        value = declaration[1].strip()

        # Handle assignments to the System namespace.
        if name.startswith("system."):

            parts = name.split(".")

            if len(parts) != 2 or not parts[1]:
                raise GoltError("Invalid system property!")

            parent = parts[0]
            property_name = parts[1]

            if parent != "system":
                raise GoltError("Unknown namespace!")

            if property_name not in system:
                raise GoltError(
                    f"Unknown system property '{property_name}'!"
                )

            new_value = get_value(value)

            # Validate ERROR_MODE.
            if property_name == "ERROR_MODE":

                if new_value not in ("stop", "pause"):
                    raise GoltError(
                        "ERROR_MODE must be 'stop' or 'pause'!"
                    )

            system[property_name] = new_value

        else:

            # Variables cannot replace constants.
            if name in constants:
                raise GoltError(
                    f"Cannot change constant '{name}'!"
                )

            # Validate the variable name.
            check_name(name, is_constant=False)

            # Calculate and save the new value.
            new_value = get_value(value)
            variables[name] = new_value

    # ======================================
    # CONST COMMAND
    # ======================================

    elif line.startswith("const "):

        declaration = line[6:].split("=", 1)

        if len(declaration) != 2:
            raise GoltError("Invalid const statement!")

        name = declaration[0].strip()
        value = declaration[1].strip()

        # Validate the constant name.
        check_name(name, is_constant=True)

        # Prevent duplicate names.
        if name in variables or name in constants:
            raise GoltError(
                f"'{name}' already exists!"
            )

        # Create the constant.
        constants[name] = get_value(value)

    # ======================================
    # UNKNOWN COMMAND
    # ======================================

    else:

        raise GoltError(
            f"Unknown command: {line}"
        )


# ==========================================
# EVALUATE AN IF CONDITION
# ==========================================

def evaluate_condition(condition):

    # Resolve the expression.
    result = get_value(condition)

    # Conditions must produce booleans.
    if not isinstance(result, bool):
        raise GoltError(
            "IF condition must evaluate to true or false!"
        )

    return result


# ==========================================
# GOLT FILE RUNNER
# ==========================================

def run_golt_file(file_path):

    # Check whether the file exists.
    if not file_path.exists():
        print("GOLT ERROR: File not found!")
        return

    # Read the entire GOLT program.
    source_code = file_path.read_text(encoding="utf-8")

    # First, understand the program's block structure.
    try:

        program = parse_program(source_code)

    except ExecutorError as error:

        print(
            f"GOLT ERROR on line {error.line_number}: {error}"
        )

        print("GOLT execution stopped.")
        return

    # Now execute the parsed program.
    execute_program(
        program,
        execute_statement,
        evaluate_condition,
        handle_runtime_error
    )


# =====
# Main function
# =====

def main():

    # Make sure the user provided a GOLT file.
    if len(sys.argv) != 2:
        print("GOLT 0.2.0")
        print("Usage: python main.py programs/hello.golt")
        return

    file_path = Path(sys.argv[1])

    run_golt_file(file_path)


if __name__ == "__main__":
    main()
