# ==========================================
# GOLT LEXER
# Version: 0.6.0
# Turns expression text into safe, readable tokens.
# ==========================================

import json
import re


class LexerError(Exception):
    pass


TOKEN_PATTERN = re.compile(
    r'\s*(?:(?P<string>"(?:\\.|[^"\\])*")'
    r'|(?P<number>(?:0|[1-9][0-9]*)(?:\.[0-9]+)?)'
    r'|(?P<comparison>==|!=|>=|<=|>|<)'
    r'|(?P<name>[A-Za-z_][A-Za-z0-9_]*)'
    r'|(?P<symbol>[+\-*/%^()\[\]{}.,=]))'
)


def tokenize(expression):
    """Read an expression from left to right without using eval()."""
    tokens = []
    position = 0

    while position < len(expression):
        if not expression[position:].strip():
            break

        match = TOKEN_PATTERN.match(expression, position)
        if not match:
            raise LexerError(f"Unexpected character '{expression[position]}'!")

        if match.group("string") is not None:
            try:
                value = json.loads(match.group("string"))
            except json.JSONDecodeError as error:
                raise LexerError("Invalid string literal!") from error
            tokens.append(("STRING", value))
        elif match.group("number") is not None:
            raw = match.group("number")
            tokens.append(("NUMBER", float(raw) if "." in raw else int(raw)))
        elif match.group("comparison") is not None:
            tokens.append(("COMPARE", match.group("comparison")))
        elif match.group("name") is not None:
            tokens.append(("NAME", match.group("name")))
        else:
            tokens.append(("SYMBOL", match.group("symbol")))

        position = match.end()

    return tokens
