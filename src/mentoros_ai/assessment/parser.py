"""Small arithmetic grammar; never use eval, sympify, or parse_expr on input text.

Supports exact decimals/fractions and polynomials in x/y/z, explicit or implicit
multiplication, and bounded integer powers. Variable denominators, functions,
general equations, sets, scientific notation, and code syntax are unsupported.
"""

import re
from dataclasses import dataclass

from sympy import Expr, Rational, Symbol

MAX_LENGTH = 256
MAX_TOKENS = 80
MAX_DEPTH = 12
MAX_DEGREE = 12
MAX_EXPONENT = 8
MAX_BITS = 4096
_TOKEN = re.compile(r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)|[xyz]|\*\*|[+\-*/^()=]")
_TRANSLATE = str.maketrans({"−": "-", "×": "*", "÷": "/"})


class MathInputError(ValueError):
    """The input falls outside the supported bounded grammar."""


@dataclass(frozen=True)
class Term:
    expression: Expr
    degree: int = 0


def normalize(text: str) -> str:
    if not text.strip() or len(text) > MAX_LENGTH:
        raise MathInputError("Input length outside supported range")
    return text.translate(_TRANSLATE).strip()


def tokenize(text: str) -> list[str]:
    tokens = []
    index = 0
    while index < len(text):
        if text[index].isspace():
            index += 1
            continue
        match = _TOKEN.match(text, index)
        if match is None:
            raise MathInputError("Unsupported notation")
        token = match.group()
        if (token[0].isdigit() or token.startswith(".")) and sum(char.isdigit() for char in token) > 12:
            raise MathInputError("Number is too large")
        tokens.append(token)
        index = match.end()
    if len(tokens) > MAX_TOKENS:
        raise MathInputError("Too many tokens")
    return tokens


class Parser:
    def __init__(self, tokens: list[str]):
        self.tokens = tokens
        self.index = 0
        self.depth = 0

    def peek(self) -> str:
        return self.tokens[self.index] if self.index < len(self.tokens) else ""

    def pop(self) -> str:
        token = self.peek()
        if not token:
            raise MathInputError("Incomplete expression")
        self.index += 1
        return token

    def bounded(self, expression: Expr, degree: int) -> Term:
        if degree > MAX_DEGREE:
            raise MathInputError("Polynomial degree exceeds limit")
        if expression.is_Rational and max(int(expression.p).bit_length(), int(expression.q).bit_length()) > MAX_BITS:
            raise MathInputError("Arithmetic magnitude exceeds limit")
        return Term(expression, degree)

    def expression(self) -> Term:
        left = self.product()
        while self.peek() in {"+", "-"}:
            operator = self.pop()
            right = self.product()
            result = left.expression + right.expression if operator == "+" else left.expression - right.expression
            left = self.bounded(result, max(left.degree, right.degree))
        return left

    def product(self) -> Term:
        left = self.unary()
        while True:
            token = self.peek()
            implicit = token in {"x", "y", "z", "("}
            if token not in {"*", "/"} and not implicit:
                break
            operator = "*" if implicit else self.pop()
            right = self.unary()
            if operator == "/":
                if not right.expression.is_Rational or right.expression == 0:
                    raise MathInputError("Only nonzero numeric denominators are supported")
                left = self.bounded(left.expression / right.expression, left.degree)
            else:
                left = self.bounded(left.expression * right.expression, left.degree + right.degree)
        return left

    def unary(self) -> Term:
        if self.peek() in {"+", "-"}:
            sign = self.pop()
            # A finite token budget also bounds chains of unary operators.
            value = self.unary()
            return Term(-value.expression if sign == "-" else value.expression, value.degree)
        return self.power()

    def power(self) -> Term:
        base = self.atom()
        if self.peek() in {"^", "**"}:
            self.pop()
            sign = -1 if self.peek() == "-" else 1
            if self.peek() in {"+", "-"}:
                self.pop()
            exponent_text = self.pop()
            if not exponent_text.isdigit() or len(exponent_text) > 2:
                raise MathInputError("Exponent must be a small integer")
            exponent = sign * int(exponent_text)
            if abs(exponent) > MAX_EXPONENT or (exponent < 0 and base.degree):
                raise MathInputError("Unsupported exponent")
            if exponent <= 0 and base.expression == 0:
                raise MathInputError("Undefined power")
            if base.expression.is_Rational:
                bits = max(int(base.expression.p).bit_length(), int(base.expression.q).bit_length())
                if bits * abs(exponent) > MAX_BITS:
                    raise MathInputError("Power exceeds arithmetic limit")
            if base.degree * max(exponent, 0) > MAX_DEGREE:
                raise MathInputError("Power exceeds degree limit")
            base = self.bounded(base.expression ** exponent, base.degree * max(exponent, 0))
        return base

    def atom(self) -> Term:
        token = self.pop()
        if token in {"x", "y", "z"}:
            return Term(Symbol(token), 1)
        if token == "(":
            self.depth += 1
            if self.depth > MAX_DEPTH:
                raise MathInputError("Nesting exceeds limit")
            value = self.expression()
            if self.pop() != ")":
                raise MathInputError("Unmatched parentheses")
            self.depth -= 1
            return value
        if token[0].isdigit() or token.startswith("."):
            # Tokenizer has already limited this string to digits and a decimal point.
            return Term(Rational(token))
        raise MathInputError("Expected a number, variable, or parentheses")


def parse_math(text: str, *, answer_variable: str | None = "x") -> Expr:
    tokens = tokenize(normalize(text))
    assignment = "=" in tokens
    if assignment:
        if len(tokens) < 3 or tokens[:2] != [answer_variable, "="] or tokens.count("=") != 1:
            raise MathInputError("Only the configured variable assignment is supported")
        tokens = tokens[2:]
    parser = Parser(tokens)
    result = parser.expression().expression
    if parser.peek():
        raise MathInputError("Unexpected trailing input")
    if assignment and result.free_symbols:
        raise MathInputError("Assignment must have a numeric right hand side")
    return result
