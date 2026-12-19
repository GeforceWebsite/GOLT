import unittest

from interpreter.executor import parse_program, execute_program, ExecutorError
from interpreter.functions import check_parameter
from interpreter.executor import split_arguments


class ReturnParsingTests(unittest.TestCase):
    def test_return_inside_function_is_parsed(self):
        program = parse_program("function f()\n return 5\nend")
        self.assertEqual(program[0]["body"][0]["type"], "return")

    def test_return_outside_function_is_rejected(self):
        with self.assertRaises(ExecutorError):
            parse_program("return 5")


class ReturnExecutionTests(unittest.TestCase):
    def run_source(self, source):
        output = []
        globals_scope = {}
        program = parse_program(source)

        def statement(code, line, scopes, evaluator):
            if code.startswith("say "):
                output.append(evaluator(code[4:], scopes))
            elif code.startswith("ParameterCheck(") and code.endswith(")"):
                args = split_arguments(code[len("ParameterCheck("):-1])
                check_parameter(args[0], args[1].strip('"'), scopes)
            elif code.startswith("let ") or "=" in code:
                assignment = code[4:] if code.startswith("let ") else code
                name, expression = assignment.split("=", 1)
                name = name.strip()
                target = next((scope for scope in reversed(scopes) if name in scope), None)
                if target is None:
                    target = scopes[-1] if scopes else globals_scope
                target[name] = evaluator(expression.strip(), scopes)

        def evaluate(expression, scopes=None, function_caller=None):
            from interpreter.parser import evaluate_expression
            values = {}
            values.update(globals_scope)
            for scope in scopes or []:
                values.update(scope)
            return evaluate_expression(expression, values, {}, {}, function_caller)

        def condition(expression, scopes, evaluator):
            return evaluator(expression, scopes)

        def handle(error, line):
            raise error

        execute_program(program, statement, condition, evaluate, handle)
        return output

    def test_returns_number_inside_assignment(self):
        output = self.run_source(
            "function add(a, b)\n return a + b\nend\nlet total = add(10, 32)\nsay total"
        )
        self.assertEqual(output, [42])

    def test_return_inside_if(self):
        output = self.run_source(
            'function choose(n)\n if n > 5 then\n return "big"\n else\n return "small"\n end\nend\nsay choose(8)\nsay choose(2)'
        )
        self.assertEqual(output, ["big", "small"])

    def test_function_without_return_can_be_called_as_a_statement(self):
        output = self.run_source("function empty()\n say 1\nend\nempty()")
        self.assertEqual(output, [1])

    def test_function_without_return_cannot_be_used_as_a_value(self):
        with self.assertRaises(Exception):
            self.run_source("function empty()\nend\nlet value = empty()")

    def test_bare_return_stops_the_function(self):
        output = self.run_source("function stopNow()\n return\n say 99\nend\nstopNow()\nsay 7")
        self.assertEqual(output, [7])

    def test_return_false_is_a_real_boolean_value(self):
        output = self.run_source("function answer()\n return false\nend\nsay answer()")
        self.assertEqual(output, [False])

    def test_return_inside_for_loop(self):
        output = self.run_source(
            "function findFirst()\n for i = 1, 5 do\n if i == 3 then\n return i\n end\n end\n return 0\nend\nsay findFirst()"
        )
        self.assertEqual(output, [3])

    def test_nested_function_calls(self):
        output = self.run_source(
            "function double(n)\n return n * 2\nend\nfunction plusOne(n)\n return double(n) + 1\nend\nsay plusOne(20)"
        )
        self.assertEqual(output, [41])

    def test_return_array(self):
        output = self.run_source(
            "function values()\n return [7, 8, 9]\nend\nlet result = values()\nsay result[2]"
        )
        self.assertEqual(output, [8])

    def test_return_inside_while_loop(self):
        output = self.run_source(
            "function findValue()\n let count = 0\n while (count < 4)\n count = count + 1\n if count == 2 then\n return count\n end\n end\n return 0\nend\nsay findValue()"
        )
        self.assertEqual(output, [2])

    def test_return_inside_abort_section(self):
        output = self.run_source(
            'function validate(value)\n ParameterCheck(value, "string")\n return "valid"\n abort\n return "invalid"\nend\nsay validate(123)'
        )
        self.assertEqual(output, ["invalid"])


if __name__ == "__main__":
    unittest.main()
