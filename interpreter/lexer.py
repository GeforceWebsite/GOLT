
# ==========================================
# GOLT LEXER
# Version: 0.4.0
# Recognizes names, numbers, operators and dots.
# ==========================================

import re


# Custom error for invalid characters.
class LexerError(Exception):
    pass


# Recognizes all supported GOLT tokens.
TOKEN_PATTERN = re.compile(
    r"\s*(?:(?P<number>(?:0|[1-9][0-9]*)(?:\.[0-9]+)?)"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<comparison>==|!=|>=|<=|>|<)"
    r"|(?P<operator>[+\-*/%^()])"
    r"|(?P<dot>\.))"
)


def tokenize(expression):

    tokens = []
    position = 0

    # Read the expression from left to right.
    while position < len(expression):

        # Stop if only spaces remain.
        if not expression[position:].strip():
            break

        # Find the next token.
        match = TOKEN_PATTERN.match(expression, position)

        # Reject unrecognized characters.
        if not match:
            raise LexerError(
                f"Unexpected character '{expression[position]}'!"
            )

        # Identify the token type.
        if match.group("number") is not None:
            tokens.append(("NUMBER", match.group("number")))

        elif match.group("name") is not None:
            tokens.append(("NAME", match.group("name")))

        elif match.group("comparison") is not None:
            tokens.append(("COMPARISON", match.group("comparison")))

        elif match.group("operator") is not None:
            tokens.append(("OPERATOR", match.group("operator")))

        # NEW: Recognize dots as separate tokens.
        elif match.group("dot") is not None:
            tokens.append(("DOT", "."))

        # Move to the next position.
        position = match.end()

    return tokens
