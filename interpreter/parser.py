# ==========================================
# GOLT PARSER
# Version: 0.5.0
# Understands and evaluates expressions.
# ==========================================

from .lexer import tokenize, LexerError


class ExpressionError(Exception):
    pass


class ExpressionParser:

    def __init__(self, tokens, variables, constants, system=None):
        self.tokens = tokens
        self.position = 0
        self.variables = variables
        self.constants = constants
        self.system = system if system is not None else {}

    def current(self):
        if self.position < len(self.tokens):
            return self.tokens[self.position]
        return None

    def match(self, value):
        token = self.current()
        if token is not None and token[1] == value:
            self.position += 1
            return True
        return False

    def is_number(self, value):
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    def apply_operator(self, left, operator, right):
        if not self.is_number(left) or not self.is_number(right):
            raise ExpressionError(
                "Mathematical operators can only be used with numbers!"
            )

        if operator == "^" and abs(right) > 1000:
            raise ExpressionError("Exponent is too large!")

        try:
            if operator == "+":
                result = left + right
            elif operator == "-":
                result = left - right
            elif operator == "*":
                result = left * right
            elif operator == "/":
                result = left / right
            elif operator == "%":
                result = left % right
            elif operator == "^":
                result = left ** right
            else:
                raise ExpressionError(f"Unknown operator '{operator}'!")
        except ZeroDivisionError:
            raise ExpressionError("Cannot divide by zero!")
        except OverflowError:
            raise ExpressionError("The result is too large!")

        if isinstance(result, complex):
            raise ExpressionError(
                "This calculation produced an unsupported number!"
            )
        return result

    def parse_additive(self):
        left = self.parse_multiplicative()
        while self.current() is not None:
            operator = self.current()[1]
            if operator not in ("+", "-"):
                break
            self.position += 1
            right = self.parse_multiplicative()
            left = self.apply_operator(left, operator, right)
        return left

    def parse_multiplicative(self):
        left = self.parse_unary()
        while self.current() is not None:
            operator = self.current()[1]
            if operator not in ("*", "/", "%"):
                break
            self.position += 1
            right = self.parse_unary()
            left = self.apply_operator(left, operator, right)
        return left

    def parse_unary(self):
        token = self.current()
        if token is not None and token[1] in ("+", "-"):
            operator = token[1]
            self.position += 1
            value = self.parse_unary()
            if not self.is_number(value):
                raise ExpressionError(
                    "Positive and negative signs require numbers!"
                )
            return -value if operator == "-" else +value
        return self.parse_power()

    def parse_power(self):
        left = self.parse_primary()
        if self.match("^"):
            right = self.parse_unary()
            left = self.apply_operator(left, "^", right)
        return left

    def parse_primary(self):
        token = self.current()
        if token is None:
            raise ExpressionError("Expected a value!")

        token_type, value = token

        if token_type == "NUMBER":
            self.position += 1
            return float(value) if "." in value else int(value)

        if token_type == "NAME":
            self.position += 1

            if value == "system":
                if not self.match("."):
                    raise ExpressionError(
                        "system is a mainspace. Access its properties using system.PROPERTY"
                    )
                property_token = self.current()
                if property_token is None or property_token[0] != "NAME":
                    raise ExpressionError(
                        "Expected a system property after the dot"
                    )
                property_name = property_token[1]
                self.position += 1
                if property_name in self.system:
                    return self.system[property_name]
                raise ExpressionError(
                    f"Unknown system property '{property_name}'"
                )

            if value == "true":
                return True
            if value == "false":
                return False
            if value in self.variables:
                return self.variables[value]
            if value in self.constants:
                return self.constants[value]
            raise ExpressionError(f"Unknown name '{value}'!")

        if value == "(":
            self.position += 1
            result = self.parse_or()
            if not self.match(")"):
                raise ExpressionError("Missing closing parenthesis!")
            return result

        raise ExpressionError(f"Unexpected token '{value}'!")

    def apply_comparison(self, left, operator, right):
        both_numbers = self.is_number(left) and self.is_number(right)
        both_booleans = isinstance(left, bool) and isinstance(right, bool)

        if operator in ("==", "!="):
            if not (both_numbers or both_booleans):
                raise ExpressionError("Cannot compare these value types!")
        elif not both_numbers:
            raise ExpressionError("Ordered comparisons require numbers!")

        if operator == "==":
            return left == right
        if operator == "!=":
            return left != right
        if operator == ">":
            return left > right
        if operator == "<":
            return left < right
        if operator == ">=":
            return left >= right
        if operator == "<=":
            return left <= right
        raise ExpressionError(f"Unknown comparison '{operator}'")

    def parse_comparison(self):
        left = self.parse_additive()
        token = self.current()
        if token is not None and token[0] == "COMPARISON":
            operator = token[1]
            self.position += 1
            right = self.parse_additive()
            return self.apply_comparison(left, operator, right)
        return left

    def parse_not(self):
        token = self.current()
        if token is not None and token[0] == "NAME" and token[1] == "not":
            self.position += 1
            value = self.parse_not()
            if not isinstance(value, bool):
                raise ExpressionError("NOT requires a boolean value!")
            return not value
        return self.parse_comparison()

    def parse_and(self):
        left = self.parse_not()
        while self.current() is not None:
            token = self.current()
            if token[0] != "NAME" or token[1] != "and":
                break
            self.position += 1
            right = self.parse_not()
            if not isinstance(left, bool) or not isinstance(right, bool):
                raise ExpressionError("AND requires boolean values!")
            left = left and right
        return left

    def parse_or(self):
        left = self.parse_and()
        while self.current() is not None:
            token = self.current()
            if token[0] != "NAME" or token[1] != "or":
                break
            self.position += 1
            right = self.parse_and()
            if not isinstance(left, bool) or not isinstance(right, bool):
                raise ExpressionError("OR requires boolean values!")
            left = left or right
        return left

    def parse(self):
        if not self.tokens:
            raise ExpressionError("Empty expression!")
        result = self.parse_or()
        if self.current() is not None:
            raise ExpressionError(
                f"Unexpected token '{self.current()[1]}'!"
            )
        return result


def evaluate_expression(expression, variables, constants, system=None):
    try:
        tokens = tokenize(expression)
    except LexerError as error:
        raise ExpressionError(str(error))

    parser = ExpressionParser(tokens, variables, constants, system)
    return parser.parse()
