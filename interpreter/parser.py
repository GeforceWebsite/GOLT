
# ==========================================
# GOLT PARSER
# Version: 0.2.0
# Understands and evaluates expressions.
# ==========================================

from .lexer import tokenize, LexerError


# Custom error for invalid expressions.
class ExpressionError(Exception):
    pass


class ExpressionParser:

    def __init__(self, tokens, variables, constants, system=None):

        # Store the tokens produced by the lexer.
        self.tokens = tokens

        # Track which token we are currently reading.
        self.position = 0

        # Connect GOLT memory to the parser.
        self.variables = variables
        self.constants = constants

        self.system = system if system is not None else {}

    # Get the current token.
    def current(self):

        if self.position < len(self.tokens):
            return self.tokens[self.position]

        return None

    # Check whether the current token matches a value.
    def match(self, value):

        token = self.current()

        if token is not None and token[1] == value:
            self.position += 1
            return True

        return False

    # Check whether a value is a number.
    def is_number(self, value):

        # Python considers True and False to be integers.
        # We specifically don't want them used in maths.
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
        )

    # Apply a mathematical operator.
    def apply_operator(self, left, operator, right):

        # GOLT's math operators only accept numbers.
        if not self.is_number(left) or not self.is_number(right):
            raise ExpressionError(
                "Mathematical operators can only be used with numbers!"
            )

        # Prevent excessively large exponents.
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
                raise ExpressionError(
                    f"Unknown operator '{operator}'!"
                )

        except ZeroDivisionError:
            raise ExpressionError("Cannot divide by zero!")

        except OverflowError:
            raise ExpressionError("The result is too large!")

        # GOLT currently supports integers and decimals,
        # not complex numbers.
        if isinstance(result, complex):
            raise ExpressionError(
                "This calculation produced an unsupported number!"
            )

        return result

    # ======================================
    # Addition and subtraction
    # ======================================

    def parse_additive(self):

        left = self.parse_multiplicative()

        # Process + and - from left to right.
        while self.current() is not None:

            operator = self.current()[1]

            if operator not in ("+", "-"):
                break

            self.position += 1
            right = self.parse_multiplicative()

            left = self.apply_operator(
                left, operator, right
            )

        return left

    # ======================================
    # Multiplication, division and remainder
    # ======================================

    def parse_multiplicative(self):

        left = self.parse_unary()

        while self.current() is not None:

            operator = self.current()[1]

            if operator not in ("*", "/", "%"):
                break

            self.position += 1
            right = self.parse_unary()

            left = self.apply_operator(
                left, operator, right
            )

        return left

    # ======================================
    # Positive and negative numbers
    # ======================================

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

            if operator == "-":
                return -value

            return +value

        return self.parse_power()

    # ======================================
    # Exponents
    # ======================================

    def parse_power(self):

        left = self.parse_primary()

        # Exponents are evaluated from right to left.
        if self.match("^"):

            right = self.parse_unary()

            left = self.apply_operator(
                left, "^", right
            )

        return left

    # ======================================
    # Numbers, names and parentheses
    # ======================================

    def parse_primary(self):

        token = self.current()

        if token is None:
            raise ExpressionError("Expected a value!")

        token_type, value = token

        # Read a number.
        if token_type == "NUMBER":

            self.position += 1

            if "." in value:
                return float(value)

            return int(value)

        # Read a variable or constant.
        if token_type == "NAME":

            self.position += 1

            if value.startswith("system."):
                property_name = value.split(".",1)[1]
                if property_name in self.system:
                    return self.system[property_name]
                raise ExpressionError(
                    f"Unknown system property '{property_name}'!"
                )


            if value == "system":
                if not self.match("."):
                    raise ExpressionError(
                        "system is a mainspace. "
                        "Access its properties using system.PROPERTY"
                    )
                property_token = self.current()

                if property_token is None or property_token[0] != "NAME":
                    raise ExpressionError(
                        "expected a system property after the dot"
                    )
                property_name = property_token[1]
                self.position += 1

                if property_name in self.system:
                    return self.system[property_name]

                raise ExpressionError(
                    f"Unknown system property '{property_name}'"
                )
            
            # GOLT boolean values.
            if value == "true":
                return True

            if value == "false":
                return False

            # Look in variable memory.
            if value in self.variables:
                return self.variables[value]

            # Look in constant memory.
            if value in self.constants:
                return self.constants[value]

            raise ExpressionError(
                f"Unknown name '{value}'!"
            )

        # Read parentheses.
        if value == "(":

            self.position += 1

            result = self.parse_or()

            # Make sure the closing parenthesis exists.
            if not self.match(")"):
                raise ExpressionError(
                    "Missing closing parenthesis!"
                )

            return result

        raise ExpressionError(
            f"Unexpected token '{value}'!"
        )

    def apply_comparison(self, left, operator, right):
        both_numbers = (
            self.is_number(left) and self.is_number(right)
        )
        both_booleans = (
            isinstance(left,bool) and isinstance(right,bool)
        )

        if operator in ("==", "!="):
            if not (both_numbers or both_booleans):
                raise ExpressionError(
                    "Cannot compare these value types!"
                )
        elif not both_numbers:
            raise ExpressionError(
                "Ordered comparisons require numbers!"
            )
        if operator == "==":
            return left == right
        elif operator == "!=":
            return left != right
        elif operator == ">":
            return left > right
        elif operator == "<":
            return left < right
        elif operator == ">=":
            return left >= right
        elif operator == "<=":
            return left <= right
        raise ExpressionError(
            f"Unknown comparison '{operator}'"
        )
    def parse_comparison(self):

    # First calculate the expression on the left.
        left = self.parse_additive()

        token = self.current()

    # Check whether a comparison operator exists.
        if token is not None and token[0] == "COMPARISON":

            operator = token[1]
            self.position += 1

            # Calculate the expression on the right.
            right = self.parse_additive()

            return self.apply_comparison(
                left, operator, right
            )
        return left

    def parse_not(self):

        token = self.current()

        # Check whether the next token is "not".
        if token is not None and token[0] == "NAME" and token[1] == "not":

            self.position += 1

            # Read the expression after NOT.
            value = self.parse_not()

            # NOT only works with booleans.
            if not isinstance(value, bool):
                raise ExpressionError(
                    "NOT requires a boolean value!"
            )

            return not value

        return self.parse_comparison()


    # ======================================
    # Logical AND
    # ======================================

    def parse_and(self):

        left = self.parse_not()

        # Process AND operators.
        while self.current() is not None:

            token = self.current()

            if token[0] != "NAME" or token[1] != "and":
                break

            self.position += 1

            right = self.parse_not()

            # AND requires two boolean values.
            if not isinstance(left, bool) or not isinstance(right, bool):
                raise ExpressionError(
                    "AND requires boolean values!"
            )

            left = left and right

        return  left


    # ======================================
    # Logical OR
    # ======================================

    def parse_or(self):

        left = self.parse_and()

        # Process OR operators.
        while self.current() is not None:

            token = self.current()

            if token[0] != "NAME" or token[1] != "or":
                break

            self.position += 1

            right = self.parse_and()

            # OR requires two boolean values.
            if not isinstance(left, bool) or not isinstance(right, bool):
                raise ExpressionError(
                    "OR requires boolean values!"
            )

            left = left or right

        return left

    
    # ======================================
    # Start parsing
    # ======================================

    def parse(self):

        if not self.tokens:
            raise ExpressionError("Empty expression!")

        result = self.parse_or()

        # Make sure there are no leftover tokens.
        if self.current() is not None:
            raise ExpressionError(
                f"Unexpected token '{self.current()[1]}'!"
            )

        return result


# ==========================================
# Public expression evaluator
# ==========================================

def evaluate_expression(expression, variables, constants, system=None):

    try:
        tokens = tokenize(expression)

    except LexerError as error:
        raise ExpressionError(str(error))

    parser = ExpressionParser(
        tokens,
        variables,
        constants,
        system
    )

    return parser.parse()
