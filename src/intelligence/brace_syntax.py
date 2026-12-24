"""Extract narrow, source-citable operations from supported syntax trees."""
from functools import lru_cache
from importlib import import_module
import re


GRAMMARS = {
    ".cpp": "cpp", ".cc": "cpp", ".hpp": "cpp", ".go": "go", ".java": "java",
    ".js": "javascript", ".rs": "rust", ".ts": "typescript",
}
MEMBERS = {
    "member_expression": "property", "selector_expression": "field",
    "field_expression": "field", "qualified_identifier": "name", "scoped_identifier": "name",
}
GUARD = re.compile(r"[A-Za-z_]\w*\s*(?:>=|<=|==|!=|>|<)\s*\d+")
NAME = re.compile(r"[A-Za-z_]\w*")


@lru_cache(maxsize=None)
def language(grammar):
    try:
        from tree_sitter import Language
        module = import_module(f"tree_sitter_{grammar}")
    except ImportError:
        return None
    capsule = module.language_typescript() if grammar == "typescript" else module.language()
    return Language(capsule)


def syntax_operations(suffix, body):
    """Return None when the grammar is unavailable, or a list of parsed operations."""
    grammar = GRAMMARS.get(suffix)
    if not grammar or (parsed_language := language(grammar)) is None:
        return None

    from tree_sitter import Parser

    root = Parser(parsed_language).parse(body.encode("utf-8")).root_node
    result = []
    pending = [root]
    while pending:
        node = pending.pop()
        if node.is_error:
            continue
        pending.extend(reversed(node.named_children))
        if node.type in ("if_statement", "if_expression"):
            condition = node.child_by_field_name("condition")
            if condition and condition.type in ("condition_clause", "parenthesized_expression"):
                condition = condition.child_by_field_name("value") or condition.named_child(0)
            if condition and condition.start_point.row == node.start_point.row == condition.end_point.row:
                text = condition.text.decode("utf-8")
                if GUARD.fullmatch(text):
                    result.append((condition.start_point.row + 1, "branch", text))
        elif node.type in ("call_expression", "method_invocation"):
            if node.type == "method_invocation":
                name = node.child_by_field_name("name") if node.child_by_field_name("object") else None
            else:
                callee = node.child_by_field_name("function")
                name = callee.child_by_field_name(MEMBERS[callee.type]) if callee and callee.type in MEMBERS else None
            if name and NAME.fullmatch(text := name.text.decode("utf-8")):
                result.append((name.start_point.row + 1, "call", text))
    return result
