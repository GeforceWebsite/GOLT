# ==========================================
# GOLT EXPRESSION PARSER
# Version: 0.7.1
# Evaluates expressions, data structures, function calls, and extensions.
# ==========================================

from .lexer import tokenize, LexerError


class ExpressionError(Exception):
    pass


def golt_type(value):
    # Whole numbers and decimal numbers share the same GOLT data type.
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


class ExpressionParser:
    def __init__(self, tokens, variables, constants=None, system=None, function_caller=None):
        self.tokens = tokens
        self.position = 0
        self.variables = variables
        self.constants = constants or {}
        self.system = system or {}
        # The executor supplies this function so expressions can call GOLT functions.
        self.function_caller = function_caller

    def current(self):
        return self.tokens[self.position] if self.position < len(self.tokens) else None

    def match(self, value):
        token = self.current()
        if token is not None and token[1] == value:
            self.position += 1
            return True
        return False

    @staticmethod
    def is_number(value):
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    def require(self, value, message=None):
        if not self.match(value):
            raise ExpressionError(message or f"Expected '{value}'!")

    def parse(self):
        if not self.tokens:
            raise ExpressionError("Empty expression!")
        result = self.parse_or()
        if self.current() is not None:
            raise ExpressionError(f"Unexpected token '{self.current()[1]}'!")
        return result

    def parse_or(self):
        left = self.parse_and()
        while self.current() == ("NAME", "or"):
            self.position += 1
            right = self.parse_and()
            if not isinstance(left, bool) or not isinstance(right, bool):
                raise ExpressionError("OR requires boolean values!")
            left = left or right
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.current() == ("NAME", "and"):
            self.position += 1
            right = self.parse_not()
            if not isinstance(left, bool) or not isinstance(right, bool):
                raise ExpressionError("AND requires boolean values!")
            left = left and right
        return left

    def parse_not(self):
        if self.current() == ("NAME", "not"):
            self.position += 1
            value = self.parse_not()
            if not isinstance(value, bool):
                raise ExpressionError("NOT requires a boolean value!")
            return not value
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_additive()
        token = self.current()
        if token and token[0] == "COMPARE":
            operator = token[1]
            self.position += 1
            right = self.parse_additive()
            if operator in ("==", "!="):
                if type(left) is not type(right) and not (self.is_number(left) and self.is_number(right)):
                    raise ExpressionError("Cannot compare these value types!")
            elif not self.is_number(left) or not self.is_number(right):
                raise ExpressionError("Ordered comparisons require numbers!")
            return {"==": left == right, "!=": left != right, ">": left > right,
                    "<": left < right, ">=": left >= right, "<=": left <= right}[operator]
        return left

    def parse_additive(self):
        left = self.parse_multiplicative()
        while self.current() and self.current()[1] in ("+", "-"):
            operator = self.current()[1]
            self.position += 1
            right = self.parse_multiplicative()
            if operator == "+" and isinstance(left, str) and isinstance(right, str):
                left = left + right
            elif self.is_number(left) and self.is_number(right):
                left = left + right if operator == "+" else left - right
            else:
                raise ExpressionError("+ and - require two numbers (or two strings for +)!")
        return left

    def parse_multiplicative(self):
        left = self.parse_unary()
        while self.current() and self.current()[1] in ("*", "/", "%"):
            operator = self.current()[1]
            self.position += 1
            right = self.parse_unary()
            if not self.is_number(left) or not self.is_number(right):
                raise ExpressionError("Mathematical operators require numbers!")
            try:
                if operator == "*":
                    left *= right
                elif operator == "/":
                    left /= right
                else:
                    left %= right
            except ZeroDivisionError as error:
                raise ExpressionError("Cannot divide by zero!") from error
        return left

    def parse_unary(self):
        if self.current() and self.current()[1] in ("+", "-"):
            operator = self.current()[1]
            self.position += 1
            value = self.parse_unary()
            if not self.is_number(value):
                raise ExpressionError("Unary signs require a number!")
            return value if operator == "+" else -value
        return self.parse_power()

    def parse_power(self):
        left = self.parse_primary()
        if self.match("^"):
            right = self.parse_unary()
            if not self.is_number(left) or not self.is_number(right):
                raise ExpressionError("Exponentiation requires numbers!")
            if abs(right) > 1000:
                raise ExpressionError("Exponent is too large!")
            left = left ** right
            if isinstance(left, complex):
                raise ExpressionError("Complex numbers are not supported!")
        return left

    def parse_primary(self):
        token = self.current()
        if token is None:
            raise ExpressionError("Expected a value!")
        kind, value = token

        if kind in ("NUMBER", "STRING"):
            self.position += 1
            result = value
        elif kind == "NAME":
            self.position += 1
            if value == "true":
                result = True
            elif value == "false":
                result = False
            elif value in ("standard", "custom") and self.current() == ("SYMBOL", "."):
                result = self.parse_extension_call(value)
            elif self.current() == ("SYMBOL", "(") and self.function_caller is not None:
                result = self.parse_function_call(value)
            elif value == "system":
                self.require(".", "Use system.PROPERTY to read system settings!")
                prop = self.current()
                if not prop or prop[0] != "NAME" or prop[1] not in self.system:
                    raise ExpressionError("Unknown system property!")
                self.position += 1
                result = self.system[prop[1]]
            elif value in self.variables:
                result = self.variables[value]
            elif value in self.constants:
                result = self.constants[value]
            else:
                raise ExpressionError(f"Unknown name '{value}'!")
        elif value == "(":
            self.position += 1
            result = self.parse_or()
            self.require(")", "Missing closing parenthesis!")
        elif value == "[":
            self.position += 1
            result = self.parse_array()
        elif value == "{":
            self.position += 1
            result = self.parse_dictionary()
        else:
            raise ExpressionError(f"Unexpected token '{value}'!")

        return self.parse_postfix(result)

    def parse_function_call(self, function_name):
        """Read functionName(argument1, argument2) inside an expression."""
        self.require("(", "Function calls must use parentheses!")
        arguments = []
        if not self.match(")"):
            while True:
                arguments.append(self.parse_or())
                if self.match(")"):
                    break
                self.require(",", "Function arguments must be separated by commas!")

        try:
            result = self.function_caller(function_name, arguments)
            if result is None:
                raise ExpressionError(
                    f"Function '{function_name}' did not return a value and cannot be used in an expression!"
                )
            return result
        except ExpressionError:
            raise
        except Exception as error:
            raise ExpressionError(str(error)) from error

    def parse_extension_call(self, category):
        """Read category.extension.function(arguments) as one function call."""
        self.require(".")
        extension_token = self.current()
        if not extension_token or extension_token[0] != "NAME":
            raise ExpressionError("Expected an extension name after the first '.'!")
        extension_name = extension_token[1]
        self.position += 1

        self.require(".", "Expected '.function' after the extension name!")
        function_token = self.current()
        if not function_token or function_token[0] != "NAME":
            raise ExpressionError("Expected an extension function name!")
        function_name = function_token[1]
        self.position += 1

        self.require("(", "Extension functions must be called with parentheses!")
        arguments = []
        if not self.match(")"):
            while True:
                arguments.append(self.parse_or())
                if self.match(")"):
                    break
                self.require(",", "Function arguments must be separated by commas!")

        if self.function_caller is None:
            raise ExpressionError("Extension functions are not available in this context!")
        qualified_name = f"{category}.{extension_name}.{function_name}"
        try:
            result = self.function_caller(qualified_name, arguments)
            if result is None:
                raise ExpressionError(
                    f"Function '{qualified_name}' did not return a value and cannot be used in an expression!"
                )
            return result
        except ExpressionError:
            raise
        except Exception as error:
            raise ExpressionError(str(error)) from error

    def parse_array(self):
        items = []
        if self.match("]"):
            return items
        while True:
            items.append(self.parse_or())
            if self.match("]"):
                break
            self.require(",", "Array values must be separated by commas!")
        if items:
            first_type = golt_type(items[0])
            if any(golt_type(item) != first_type for item in items):
                raise ExpressionError("All values in an array must have the same data type!")
        return items

    def parse_dictionary(self):
        result = {}
        if self.match("}"):
            return result
        while True:
            key = self.current()
            if not key or key[0] != "STRING":
                raise ExpressionError("Dictionary keys must be strings!")
            self.position += 1
            self.require("=", "Use '=' between a dictionary key and its value!")
            if key[1] in result:
                raise ExpressionError(f"Duplicate dictionary key '{key[1]}'!")
            result[key[1]] = self.parse_or()
            if self.match("}"):
                break
            self.require(",", "Dictionary entries must be separated by commas!")
        return result

    def parse_postfix(self, value):
        while True:
            if self.match("["):
                key = self.parse_or()
                self.require("]", "Missing closing bracket!")
                if isinstance(value, list):
                    if not isinstance(key, int) or isinstance(key, bool) or key < 1 or key > len(value):
                        raise ExpressionError("Array index is out of range! Array indexes start at 1.")
                    value = value[key - 1]
                elif isinstance(value, dict):
                    if not isinstance(key, str):
                        raise ExpressionError("Dictionary keys must be strings!")
                    if key not in value:
                        raise ExpressionError(f"Dictionary key '{key}' was not found!")
                    value = value[key]
                else:
                    raise ExpressionError("Only arrays and dictionaries can be indexed!")
            elif self.match("."):
                method_token = self.current()
                if not method_token or method_token[0] != "NAME":
                    raise ExpressionError("Expected a method name after '.'!")
                method = method_token[1]
                self.position += 1
                if method == "length" and isinstance(value, list):
                    value = len(value)
                    continue
                self.require("(", "Methods must be called with parentheses!")
                args = []
                if not self.match(")"):
                    while True:
                        args.append(self.parse_or())
                        if self.match(")"):
                            break
                        self.require(",", "Method arguments must be separated by commas!")
                value = self.call_method(value, method, args)
            else:
                break
        return value

    def call_method(self, value, method, args):
        if isinstance(value, list):
            if method == "add" and len(args) == 1:
                item = args[0]
                if value and golt_type(item) != golt_type(value[0]):
                    raise ExpressionError("Array items must all have the same data type!")
                value.append(item)
                return None
            if method == "remove" and len(args) == 1:
                index = args[0]
                if not isinstance(index, int) or isinstance(index, bool) or index < 1 or index > len(value):
                    raise ExpressionError("Array remove index is out of range!")
                return value.pop(index - 1)
            if method == "contains" and len(args) == 1:
                return next(
                    (item for item in value if golt_type(item) == golt_type(args[0]) and item == args[0]),
                    False,
                )
        if isinstance(value, dict):
            if method == "remove" and len(args) == 1 and isinstance(args[0], str):
                if args[0] not in value:
                    raise ExpressionError(f"Dictionary key '{args[0]}' was not found!")
                return value.pop(args[0])
            if method == "has" and len(args) == 1 and isinstance(args[0], str):
                return args[0] in value
        raise ExpressionError(f"Unknown method '{method}' or invalid arguments!")


def evaluate_expression(expression, variables, constants=None, system=None, function_caller=None):
    try:
        tokens = tokenize(expression)
    except LexerError as error:
        raise ExpressionError(str(error)) from error
    return ExpressionParser(
        tokens, variables, constants, system, function_caller
    ).parse()
