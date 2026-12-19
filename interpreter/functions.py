# ==========================================
# GOLT FUNCTION MANAGER
# Version: 0.7.1
# Handles functions, parameters, and abort sections.
# ==========================================


class ReturnSignal(Exception):
    """Internal signal that carries a value out of a GOLT function."""

    def __init__(self, value):
        self.value = value
        super().__init__("GOLT function returned a value.")


class ParameterCheckError(Exception):
    """Raised when ParameterCheck finds a value with the wrong type."""

    def __init__(self, parameter_name, expected_type, actual_type):
        self.parameter_name = parameter_name
        self.expected_type = expected_type
        self.actual_type = actual_type
        super().__init__(
            f"Parameter '{parameter_name}' expected {expected_type}, received {actual_type}."
        )


class FunctionManager:
    def __init__(self, max_call_depth=100):
        self.functions = {}
        self.max_call_depth = max_call_depth

    def register(self, function_node):
        """Register a GOLT function."""
        name = function_node["name"]
        if name in self.functions:
            raise ValueError(f"Function '{name}' is already defined.")
        self.functions[name] = function_node

    def get(self, name):
        return self.functions.get(name)

    def check_depth(self, call_depth):
        if call_depth >= self.max_call_depth:
            raise ValueError("Maximum function call depth reached.")

    @staticmethod
    def value_type(value):
        # bool must be checked before number because Python treats bool as an int.
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, (int, float)):
            return "number"
        if isinstance(value, str):
            return "string"
        if isinstance(value, list):
            return "array"
        if isinstance(value, dict):
            return "dictionary"
        return "unknown"

    def invoke(self, name, arguments, call_depth, run_nodes, evaluate_value, parent_scopes):
        """Evaluate source-code arguments, then call the shared value-based runner."""
        values = [evaluate_value(argument, parent_scopes) for argument in arguments]
        return self.invoke_values(
            name, values, call_depth, run_nodes, evaluate_value, parent_scopes
        )

    def invoke_values(self, name, values, call_depth, run_nodes, evaluate_value, parent_scopes):
        """Call a function when its arguments have already been evaluated."""
        function = self.get(name)
        if function is None:
            raise ValueError(f"Function '{name}' is not defined.")
        self.check_depth(call_depth)

        parameters = function["parameters"]
        if len(values) != len(parameters):
            raise ValueError(
                f"Function '{name}' expects {len(parameters)} argument(s), received {len(values)}."
            )

        # Each call gets a fresh local scope for its parameters.
        function_scope = dict(zip(parameters, values))
        function_scopes = parent_scopes + [function_scope]

        try:
            run_nodes(function["body"], function_scopes, call_depth + 1)
        except ReturnSignal as signal:
            # RETURN immediately exits the function and sends its value to the caller.
            return signal.value
        except ParameterCheckError:
            # A failed parameter check skips the normal body and runs ABORT.
            if function["abort"]:
                try:
                    run_nodes(function["abort"], function_scopes, call_depth + 1)
                except ReturnSignal as signal:
                    return signal.value
            return None
        return None


def check_parameter(name, expected_type, local_scopes):
    """Check a parameter's GOLT data type."""
    supported = {"string", "number", "boolean", "array", "dictionary"}
    if expected_type not in supported:
        raise ValueError(f"Unknown parameter type '{expected_type}'.")

    value = None
    found = False
    for scope in reversed(local_scopes):
        if name in scope:
            value = scope[name]
            found = True
            break
    if not found:
        raise ValueError(f"ParameterCheck cannot find parameter '{name}'.")

    actual_type = FunctionManager.value_type(value)
    if actual_type != expected_type:
        raise ParameterCheckError(name, expected_type, actual_type)
    return True
