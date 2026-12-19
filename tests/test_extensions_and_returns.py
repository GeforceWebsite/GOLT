import tempfile
import unittest
from pathlib import Path

import main
from interpreter.executor import parse_program, execute_program


class ExtensionReturnIntegrationTests(unittest.TestCase):
    def run_program(self, source, extension_root):
        """Run a small GOLT program and collect its SAY output."""
        main.variables.clear()
        main.constants.clear()
        output = []
        program = parse_program(source)

        def statement(code, line, scopes, evaluator):
            # The test only needs SAY, so keep this runner small and easy to read.
            if code.startswith("say "):
                output.append(evaluator(code[4:].strip(), scopes))
            else:
                main.execute_statement(code, line, scopes, evaluator)

        def condition(expression, scopes, evaluator):
            result = evaluator(expression, scopes)
            if not isinstance(result, bool):
                raise ValueError("Condition must be true or false.")
            return result

        def handle_error(error, line):
            raise error

        execute_program(
            program,
            statement,
            condition,
            main.get_value,
            handle_error,
            extension_root=extension_root,
        )
        return output

    def test_golt_extension_function_can_return_a_value(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            extension = root / "custom" / "math"
            extension.mkdir(parents=True)
            (extension / "extension_info.txt").write_text(
                "name = math\nversion = 1.0.0\ngolt_entry = main.golt\n",
                encoding="utf-8",
            )
            (extension / "main.golt").write_text(
                "function double(value)\n    return value * 2\nend\n",
                encoding="utf-8",
            )

            output = self.run_program(
                'import custom math\nlet answer = custom.math.double(21)\nsay answer',
                root,
            )

        self.assertEqual(output, [42])

    def test_python_extension_can_return_a_value_into_golt(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            extension = root / "custom" / "math"
            extension.mkdir(parents=True)
            (extension / "extension_info.txt").write_text(
                "name = math\nversion = 1.0.0\npython_entry = main.py\n",
                encoding="utf-8",
            )
            (extension / "main.py").write_text(
                "def add(left, right):\n"
                "    return left + right\n\n"
                "def register():\n"
                "    return {\"add\": add}\n",
                encoding="utf-8",
            )

            output = self.run_program(
                'import custom math\nsay custom.math.add(19, 23)',
                root,
            )

        self.assertEqual(output, [42])


if __name__ == "__main__":
    unittest.main()
