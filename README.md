GOLT 0.7.0 - EXTENSION SYSTEM
============================

This build adds standard/custom imports and hybrid Python + GOLT extensions.

IMPORT SYNTAX
-------------
import standard ai
import custom link

Every extension is called through its full namespace:
custom.link.someFunction()
standard.ai.generate("Hello!")

EXTENSION FOLDER
----------------
An extension is stored in a folder under either standard/ or custom/.
It must contain extension_info.txt and at least one entry file.

Example hybrid extension:
custom/link/
    extension_info.txt
    main.golt
    main.py

MANIFEST FORMAT
---------------
name = link
version = 1.0.0
golt_entry = main.golt
python_entry = main.py

Use golt_entry only for a GOLT-only extension, python_entry only for a
Python-only extension, or both for a hybrid extension. The name must match
the folder name. Entry file paths must stay inside the extension folder.

PYTHON EXTENSION RULE
---------------------
A Python entry file must define register(). It can import helper files from
its own extension folder using relative imports. register() returns a dictionary
mapping GOLT function names to Python functions, for example:

def double(value):
    return value * 2

def register():
    return {"double": double}

GOLT can then call custom.example.double(5).

GOLT EXTENSION RULE
-------------------
A GOLT entry file contains function definitions only. The imported function
names are placed in the extension namespace. A GOLT extension function can
call Python functions in the same hybrid extension using the full namespace.

IMPORTANT SECURITY NOTE
----------------------
Python extensions are actual Python programs. Loading one executes its Python
code with the same permissions as the GOLT interpreter. Only load extensions
from sources you trust. The extension loader checks file paths and function
exports, but it is not a Python sandbox.

RUNNING
-------
Run a GOLT program from the project folder:
    python main.py examples_extensions.golt

Run tests:
    python -m unittest discover -s tests -v
