# ==========================================
# GOLT LEXER
# Version: 0.5
# Recognizes names, numbers, operators and dots.
# ==========================================

import re


class LexerError(Exception):
    pass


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

        if not expression[position:].strip():
            break

        match = TOKEN_PATTERN.match(expression, position)

        if not match:
            raise LexerError(
                f"Unexpected character '{expression[position]}'!"
            )

        if match.group("number") is not None:
            tokens.append(("NUMBER", match.group("number")))
        elif match.group("name") is not None:
            tokens.append(("NAME", match.group("name")))
        elif match.group("comparison") is not None:
            tokens.append(("COMPARISON", match.group("comparison")))
        elif match.group("operator") is not None:
            tokens.append(("OPERATOR", match.group("operator")))
        elif match.group("dot") is not None:
            tokens.append(("DOT", "."))

        position = match.end()

    return tokens
