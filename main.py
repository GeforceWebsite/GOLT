
# =====
# GOLT language
# V : 0.2.1
# Features:
# - Variables
# - Mathematical expressions
# - Error handling
# =====

from pathlib import Path
from interpreter.parser import evaluate_expression, ExpressionError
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
    reserved = {"let", "const", "say", "true", "false", "system"}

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

def run_golt_file(file_path):

    # Check whether the file exists.
    if not file_path.exists():
        print("GOLT ERROR: File not found!")
        return

    # Read all code inside the file.
    source_code = file_path.read_text(encoding="utf-8")

    # Process the code one line at a time.
    for line_number, raw_line in enumerate(
        source_code.splitlines(), start=1
    ):

        # Remove extra spaces.
        line = raw_line.strip()

        # Ignore empty lines and GOLT comments.
        if not line or line.startswith("--"):
            continue

        try:

            # =====
            # Command: say
            # =====

            if line.startswith("say "):

                message = line[4:].strip()

                # Resolve and print the value.
                print(f"[GOLT Line {line_number}] {get_value(message)}")

            # =====
            # Command: let
            # =====

            elif line.startswith("let "):

                # Separate the variable name and value.
                declaration = line[4:].split("=", 1)

                if len(declaration) != 2:
                    raise GoltError("Invalid let command!")

                name = declaration[0].strip()
                value = declaration[1].strip()

                # Variables cannot replace constants.

                if name.startswith("system."):
                    parts = name.split(".")

                    if len(parts) != 2 or not parts[1]:
                        raise GoltError("Invalid system property")

                    parent = parts[0]
                    property_name = parts[1]

                    if parent != "system":
                        raise GoltError("Unknown namespace")

                    if property_name not in system:
                        raise GoltError(
                            f"Unknown system property '{property_name}'"
                        )
                    new_value = get_value(value)

                    if property_name == "ERROR_MODE":
                        if new_value not in ("stop", "pause"):
                            raise GoltError(
                                "ERROR_MODE must be 'stop' or 'pause'"
                            )
                    
                    system[property_name] = new_value
                else:
                    if name in constants:
                        raise GoltError(
                            f"Cannot change constant '{name}'!"
                        )
                    check_name(name, is_constant=False)

                    new_value = get_value(value)

                    variables[name] = new_value


            # =====
            # Command: const
            # =====

            elif line.startswith("const "):

                # Separate the constant name and value.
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

            # =====
            # Unknown command
            # =====

            else:
                raise GoltError(f"Unknown command: {line}")

        except GoltError as error:

            # Display the error and its line number.
            print(f"GOLT ERROR on line {line_number}: {error}")

            #STOP
            if system["ERROR_MODE"] == "stop":
                print("GOLT execution stopped.")
                return
            # pause mode
            elif system["ERROR_MODE"] == "pause":
                print("\nGOLT execution paused.")

                action = input(
                    "Press ENTER to continue, or type stop to end:"
                )
                if action.strip().lower() == "stop":
                    print("GOLT execution stopped")
                    return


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
