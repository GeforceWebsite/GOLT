# Regression tests for language features that existed before 0.7.0.

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import main
from interpreter.executor import execute_program, parse_program


class RegressionTests(unittest.TestCase):
    def test_arrays_dictionaries_functions_and_loops_still_work(self):
        source = '''
let numbers = [10, 20, 30]
numbers[2] = 50
numbers.add(60)
say numbers[2]
say numbers.length
let player = {"name" = "Alex", "score" = 100}
say player["name"]
function double(value)
    ParameterCheck(value, "number")
    say value * 2
    abort
        say "Wrong type"
end
double(4)
for i = 1, 2 do
    say i
end
'''
        main.variables = {}
        main.constants = {}
        program = parse_program(source)
        output = io.StringIO()
        errors = []

        def handle_error(error, line):
            errors.append(str(error))
            return False

        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(output):
            execute_program(program, main.execute_statement, main.evaluate_condition,
                            main.get_value, handle_error)

        self.assertEqual(errors, [])
        self.assertIn("[GOLT Line 5] 50", output.getvalue())
        self.assertIn("[GOLT Line 6] 4", output.getvalue())
        self.assertIn("[GOLT Line 8] Alex", output.getvalue())
        self.assertIn("[GOLT Line 11] 8", output.getvalue())
        self.assertIn("[GOLT Line 17] 1", output.getvalue())
        self.assertIn("[GOLT Line 17] 2", output.getvalue())


if __name__ == "__main__":
    unittest.main()
