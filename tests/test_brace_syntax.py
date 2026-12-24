import unittest

from src.intelligence.brace_syntax import language
from src.intelligence.code_analysis import operations


@unittest.skipUnless(language("javascript"), "Tree-sitter grammars are optional for direct execution")
class BraceSyntaxTests(unittest.TestCase):
    def test_qualified_calls_across_supported_languages(self):
        for path, source, line in (
            ("example.java", "class Example { void run() {\n  store.write(1);\n} }", 2),
            ("example.cpp", "void run() {\n  store.write(1);\n}", 2),
            ("example.js", "const fake = /store.remove()/;\nstore.write(1);", 2),
            ("example.ts", "interface Store { write(n: number): void; }\nstore.write(1);", 2),
            ("example.go", "package example\nfunc run() {\n  store.Write(1)\n}", 3),
            ("example.rs", "fn run() {\n  store.write(1);\n}", 2),
        ):
            with self.subTest(path=path):
                self.assertEqual(list(operations(path, source)),
                                 [(line, "call", "Write" if path.endswith(".go") else "write")])

    def test_multiline_calls_use_the_method_line(self):
        source = "const label = '🧪';\nstore\n  .write\n  (label);"
        self.assertEqual(list(operations("example.js", source)), [(3, "call", "write")])
