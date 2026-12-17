# ==========================================
# GOLT LANGUAGE
# Version: 0.7.0
# Adds standard, custom, Python, and hybrid extensions.
# ==========================================

from pathlib import Path
import re
import sys

from interpreter.parser import evaluate_expression, ExpressionError
from interpreter.executor import parse_program, execute_program, ExecutorError, split_arguments
from interpreter.functions import check_parameter


class GoltError(Exception):
    pass


variables = {}
constants = {}
system = {"ERROR_MODE": "stop", "VERSION": "0.7.0", "DEBUG": False}

RESERVED = {
    "let", "local", "const", "say", "true", "false", "system", "not",
    "and", "or", "then", "if", "else", "end", "for", "do", "term",
    "soft", "hard", "while", "function", "abort", "ParameterCheck", "import"
}


def check_name(name, is_constant=False):
    pattern = r"[A-Z][A-Za-z0-9_]*" if is_constant else r"[a-z][A-Za-z0-9_]*"
    if not re.fullmatch(pattern, name):
        kind = "Constant" if is_constant else "Variable"
        start = "uppercase" if is_constant else "lowercase"
        raise GoltError(f"{kind} '{name}' must start with an {start} letter!")
    if name in RESERVED:
        raise GoltError(f"'{name}' is a reserved word!")


def combine_variables(local_scopes=None):
    visible = dict(variables)
    for scope in (local_scopes or []):
        visible.update(scope)
    return visible


def find_local_scope(name, local_scopes):
    for scope in reversed(local_scopes or []):
        if name in scope:
            return scope
    return None


def get_value(expression, local_scopes=None, function_resolver=None):
    """Evaluate an expression, optionally allowing namespaced extension calls."""
    try:
        return evaluate_expression(
            expression,
            combine_variables(local_scopes),
            constants,
            system,
            function_resolver,
        )
    except ExpressionError as error:
        raise GoltError(str(error)) from error


def split_assignment(text):
    """Find the first standalone '=' outside strings and brackets."""
    quote = False
    escaped = False
    depth = 0
    for index, char in enumerate(text):
        if quote:
            if char == '"' and not escaped:
                quote = False
            if char == "\\" and not escaped:
                escaped = True
            else:
                escaped = False
            continue
        if char == '"':
            quote = True
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "=" and depth == 0:
            before = text[index - 1] if index else ""
            after = text[index + 1] if index + 1 < len(text) else ""
            if before not in "=!<>" and after != "=":
                return text[:index].strip(), text[index + 1:].strip()
    raise GoltError("Expected '=' in assignment!")


def assign_target(target, value, local_scopes, evaluator=None):
    """Assign a variable or an indexed array/dictionary item."""
    match = re.match(r"^([a-z][A-Za-z0-9_]*)(.*)$", target)
    if not match:
        raise GoltError("Invalid assignment target!")
    name, suffix = match.groups()

    # Function parameters keep the exact spelling used in their definition.
    if not any(name in scope for scope in reversed(local_scopes or [])):
        check_name(name)
    if name in constants:
        raise GoltError(f"Cannot change constant '{name}'!")

    scope = find_local_scope(name, local_scopes)
    if not suffix:
        if scope is not None:
            scope[name] = value
        else:
            variables[name] = value
        return

    visible = combine_variables(local_scopes)
    if name not in visible:
        raise GoltError(f"Unknown variable '{name}'!")
    current = visible[name]

    # Read each bracket expression, respecting nested brackets and strings.
    parts = []
    position = 0
    while position < len(suffix):
        if suffix[position].isspace():
            position += 1
            continue
        if suffix[position] != "[":
            raise GoltError("Indexed assignments must use brackets!")
        start = position + 1
        depth = 1
        in_string = False
        escaped = False
        position += 1
        while position < len(suffix) and depth:
            char = suffix[position]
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
                elif char == "[":
                    depth += 1
                elif char == "]":
                    depth -= 1
            position += 1
        if depth:
            raise GoltError("Missing closing bracket in assignment!")
        parts.append(suffix[start:position - 1].strip())

    if not parts:
        raise GoltError("Invalid indexed assignment!")
    evaluate_key = evaluator or (lambda expression, scopes=None: get_value(expression, scopes))
    keys = [evaluate_key(part, local_scopes) for part in parts]
    for key in keys[:-1]:
        if isinstance(current, list):
            if not isinstance(key, int) or isinstance(key, bool) or not 1 <= key <= len(current):
                raise GoltError("Array index is out of range!")
            current = current[key - 1]
        elif isinstance(current, dict):
            if key not in current:
                raise GoltError(f"Dictionary key '{key}' was not found!")
            current = current[key]
        else:
            raise GoltError("Only arrays and dictionaries can be indexed!")

    key = keys[-1]
    if isinstance(current, list):
        if not isinstance(key, int) or isinstance(key, bool) or not 1 <= key <= len(current):
            raise GoltError("Array index is out of range!")
        from interpreter.parser import golt_type
        if current and golt_type(value) != golt_type(current[0]):
            raise GoltError("Array items must all have the same data type!")
        current[key - 1] = value
    elif isinstance(current, dict):
        if not isinstance(key, str):
            raise GoltError("Dictionary keys must be strings!")
        current[key] = value
    else:
        raise GoltError("Only arrays and dictionaries can be indexed!")


def handle_runtime_error(error, line_number):
    print(f"GOLT ERROR on line {line_number}: {error}")
    if system["ERROR_MODE"] == "pause":
        action = input("GOLT execution paused. Press ENTER to continue, or type STOP: ")
        if action.strip().lower() != "stop":
            return True
    print("GOLT execution stopped.")
    return False


def execute_statement(line, line_number, local_scopes=None, evaluator=None):
    local_scopes = local_scopes or []
    evaluate = evaluator or (lambda expression, scopes=None: get_value(expression, scopes))

    if line.startswith("say "):
        print(f"[GOLT Line {line_number}] {evaluate(line[4:].strip(), local_scopes)}")
        return

    if line.startswith("ParameterCheck(") and line.endswith(")"):
        inside = line[len("ParameterCheck("):-1]
        args = split_arguments(inside)
        if len(args) != 2 or not re.fullmatch(r'"(string|number|boolean|array|dictionary)"', args[1]):
            raise GoltError('Expected: ParameterCheck(parameterName, "string")')
        parameter_name = args[0].strip()
        expected = args[1][1:-1]
        check_parameter(parameter_name, expected, local_scopes)
        return

    if line.startswith("local "):
        if not local_scopes:
            raise GoltError("LOCAL variables can only be declared inside a loop or function!")
        target, expression = split_assignment(line[6:])
        check_name(target)
        if target in constants:
            raise GoltError(f"Cannot use the name of constant '{target}'!")
        local_scopes[-1][target] = evaluate(expression, local_scopes)
        return

    if line.startswith("let "):
        target, expression = split_assignment(line[4:])
        if target.startswith("system."):
            property_name = target.split(".", 1)[1]
            if property_name not in system:
                raise GoltError(f"Unknown system property '{property_name}'!")
            new_value = evaluate(expression, local_scopes)
            if property_name == "ERROR_MODE" and new_value not in ("stop", "pause"):
                raise GoltError("ERROR_MODE must be 'stop' or 'pause'!")
            system[property_name] = new_value
        else:
            assign_target(target, evaluate(expression, local_scopes), local_scopes, evaluate)
        return

    if line.startswith("const "):
        name, expression = split_assignment(line[6:])
        check_name(name, is_constant=True)
        if name in variables or name in constants:
            raise GoltError(f"'{name}' already exists!")
        constants[name] = evaluate(expression, local_scopes)
        return

    # Indexed assignments such as numbers[1] = 50 do not use LET.
    if "=" in line:
        target, expression = split_assignment(line)
        assign_target(target, evaluate(expression, local_scopes), local_scopes, evaluate)
        return

    # Standalone array/dictionary methods and namespaced extension calls.
    if re.search(r"\.[A-Za-z][A-Za-z0-9_]*\s*\(", line):
        evaluate(line, local_scopes)
        return

    raise GoltError(f"Unknown command: {line}")


def evaluate_condition(expression, local_scopes=None, evaluator=None):
    evaluate = evaluator or (lambda text, scopes=None: get_value(text, scopes))
    result = evaluate(expression, local_scopes)
    if not isinstance(result, bool):
        raise GoltError("Condition must evaluate to true or false!")
    return result


def run_golt_file(file_path):
    global variables, constants
    variables, constants = {}, {}
    file_path = Path(file_path)
    if not file_path.exists():
        print("GOLT ERROR: File not found!")
        return

    source = file_path.read_text(encoding="utf-8")
    try:
        program = parse_program(source)
    except ExecutorError as error:
        print(f"GOLT ERROR on line {error.line_number}: {error}")
        print("GOLT execution stopped.")
        return

    # Extensions live beside main.py, not beside the program being executed.
    extension_root = Path(__file__).resolve().parent
    execute_program(
        program,
        execute_statement,
        evaluate_condition,
        get_value,
        handle_runtime_error,
        extension_root=extension_root,
    )


def main():
    if len(sys.argv) != 2:
        print("GOLT 0.7.0")
        print("Usage: python main.py programs/hello.golt")
        return
    run_golt_file(Path(sys.argv[1]))


if __name__ == "__main__":
    main()
