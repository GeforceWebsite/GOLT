GOLT 0.7.1 - FUNCTION RETURN VALUES
===================================

This release is based on the original GOLT 0.7.0 project files.
It adds function return values and keeps the existing 0.7.0 extension system.

RETURN EXAMPLE
--------------
function addNumbers(a, b)
    return a + b
end

let result = addNumbers(10, 20)
say result

The function returns 30. RETURN exits the current function immediately.
A function without a return value can still be called as a statement, but
cannot be used as part of an expression.

RETURN RULES
------------
- return expression sends that value back to the caller and ends the function.
- return by itself ends the function without a value.
- A function that reaches end without RETURN has no return value.
- RETURN works inside IF, FOR, WHILE, and ABORT sections.
- RETURN is only allowed inside a function.
- Strings, numbers, booleans, arrays, and dictionaries can be returned.

EXISTING EXTENSIONS
-------------------
The existing 0.7.0 extension system remains included:
- import standard name
- import custom name
- standard.extension.function(...)
- custom.extension.function(...)

An extension folder uses extension_info.txt and may contain a GOLT entry,
a Python entry, or both. Python extensions execute with the permissions of
the interpreter, so only load extensions from sources you trust.

RUNNING GOLT
------------
Run a GOLT program from the project folder:
    python main.py examples_returns.golt

Run all tests:
    python -m unittest discover -s tests -v

GITHUB AUTOMATIC REPOSITORY SYNC
--------------------------------
The file .github/workflows/sync-golt-release.yml can copy release files into
the GitHub repository automatically after a release is published.

One-time setup:
1. Copy the workflow file to .github/workflows/sync-golt-release.yml in your
   repository's default branch and commit it.
2. In GitHub repository Settings > Actions > General, allow Actions to have
   read and write permissions for repository contents.

For each release, attach the patch ZIP using this exact asset name:
    GOLT_0.7.1_patch.zip

The ZIP must contain one top-level folder named GOLT_0.7.1. Publishing the
GitHub release and attaching its ZIP are still manual; syncing the files into
the repository happens automatically after publication.
