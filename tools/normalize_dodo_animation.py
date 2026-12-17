import json
import re
import sys
from pathlib import Path


def split_statements(expression):
    statements = []
    start = 0
    depth = 0
    quote = None
    escaped = False
    for index, character in enumerate(expression):
        if quote is not None:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            continue
        if character in ("'", '"'):
            quote = character
        elif character == "(":
            depth += 1
        elif character == ")":
            depth = max(0, depth - 1)
        elif character == ";" and depth == 0:
            part = expression[start:index].strip()
            if part:
                statements.append(part)
            start = index + 1
    tail = expression[start:].strip()
    if tail:
        statements.append(tail)
    return statements


def matching_parenthesis(expression, opening):
    depth = 0
    quote = None
    escaped = False
    for index in range(opening, len(expression)):
        character = expression[index]
        if quote is not None:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            continue
        if character in ("'", '"'):
            quote = character
        elif character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
            if depth == 0:
                return index
    return None


def extract_compound_return(expression):
    pairs = []
    stack = []
    quote = None
    escaped = False
    for index, character in enumerate(expression):
        if quote is not None:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            continue
        if character in ("'", '"'):
            quote = character
        elif character == "(":
            stack.append(index)
        elif character == ")" and stack:
            pairs.append((stack.pop(), index))
    for opening, closing in sorted(pairs):
        statements = split_statements(expression[opening + 1:closing])
        if len(statements) < 2 or not re.match(r"^return\b", statements[-1], re.IGNORECASE):
            continue
        returned = re.sub(r"^return\s+", "", statements[-1], count=1, flags=re.IGNORECASE).strip()
        if returned:
            rewritten = expression[:opening] + "(" + returned + ")" + expression[closing + 1:]
            return statements[:-1], rewritten
    return None


def rewrite_negative_function_calls(expression):
    rewritten = []
    index = 0
    quote = None
    escaped = False
    while index < len(expression):
        character = expression[index]
        if quote is not None:
            rewritten.append(character)
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
            index += 1
            continue
        if character in ("'", '"'):
            quote = character
            rewritten.append(character)
            index += 1
            continue
        if character != "-":
            rewritten.append(character)
            index += 1
            continue
        previous = next((value for value in reversed(expression[:index]) if not value.isspace()), "")
        if previous and previous not in "(,+-*/?=:^":
            rewritten.append(character)
            index += 1
            continue
        operand_start = index + 1
        while operand_start < len(expression) and expression[operand_start].isspace():
            operand_start += 1
        if operand_start >= len(expression):
            rewritten.append(character)
            index += 1
            continue
        if expression[operand_start] == "(":
            closing = matching_parenthesis(expression, operand_start)
            operand_end = None if closing is None else closing + 1
        else:
            match = re.match(r"[A-Za-z_][A-Za-z0-9_.]*", expression[operand_start:])
            if not match:
                operand_end = None
            else:
                name_end = operand_start + match.end()
                if name_end < len(expression) and expression[name_end] == "(":
                    closing = matching_parenthesis(expression, name_end)
                    operand_end = None if closing is None else closing + 1
                else:
                    operand_end = name_end
        if operand_end is None:
            rewritten.append(character)
            index += 1
            continue
        operand = expression[operand_start:operand_end]
        rewritten.append("(0 - " + operand + ")")
        index = operand_end
    return "".join(rewritten)


def normalize_expression(expression):
    nullish = re.compile(
        r"\b((?:v|q|t|c)\.[A-Za-z_][A-Za-z0-9_.]*)\s*\?\?\s*(-?(?:\d+(?:\.\d*)?|\.\d+))"
    )

    def replace_nullish(match):
        variable, default = match.group(1), match.group(2)
        if float(default) == 0:
            return variable
        return (
            "math.lerp(" + variable + ", " + default
            + ", math.clamp(1 - math.abs(" + variable + ") * 1000000000000, 0, 1))"
        )

    rewritten = nullish.sub(replace_nullish, expression)
    statements = split_statements(rewritten)
    flattened = []
    for statement in statements:
        current = statement
        while True:
            extracted = extract_compound_return(current)
            if extracted is None:
                break
            assignments, current = extracted
            flattened.extend(assignments)
        flattened.append(current)
    if flattened:
        rewritten = "; ".join(flattened)
    return rewrite_negative_function_calls(rewritten)


def normalize(document):
    def visit(value):
        if isinstance(value, dict):
            return {key: visit(child) for key, child in value.items()}
        if isinstance(value, list):
            return [visit(child) for child in value]
        if isinstance(value, str):
            return normalize_expression(value)
        return value

    document["animations"] = visit(document.get("animations", {}))
    return document


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: normalize_dodo_animation.py INPUT OUTPUT")
    source = Path(sys.argv[1])
    destination = Path(sys.argv[2])
    document = json.loads(source.read_text(encoding="utf-8-sig"))
    result = normalize(document)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
