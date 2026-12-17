# ==========================================
# GOLT EXTENSION LOADER
# Version: 0.7.0
# Loads GOLT, Python, and hybrid extensions.
# ==========================================

from dataclasses import dataclass
import importlib.util
import re
import sys
from pathlib import Path


class ExtensionLoadError(Exception):
    """A clear error raised when an extension cannot be loaded."""


@dataclass
class LoadedExtension:
    category: str
    name: str
    python_functions: dict
    golt_functions: list


class ExtensionLoader:
    # These rules keep folder and file names predictable.
    NAME_PATTERN = re.compile(r"[a-z][a-z0-9_]*\Z")
    FUNCTION_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
    ALLOWED_KEYS = {"name", "version", "golt_entry", "python_entry"}

    def __init__(self, root_directory):
        self.root_directory = Path(root_directory).resolve()
        self.loaded = {}

    def load(self, category, name):
        """Load one extension and cache it so it is only loaded once."""
        if category not in {"standard", "custom"}:
            raise ExtensionLoadError("Import category must be 'standard' or 'custom'.")
        if not self.NAME_PATTERN.fullmatch(name):
            raise ExtensionLoadError("Extension names must start lowercase and use letters, numbers, or underscores.")

        key = (category, name)
        if key in self.loaded:
            return self.loaded[key]

        folder = (self.root_directory / category / name).resolve()
        if not folder.is_relative_to(self.root_directory):
            raise ExtensionLoadError("Invalid extension folder path.")
        if not folder.is_dir():
            raise ExtensionLoadError(f"Extension '{category}.{name}' was not found.")

        manifest_path = folder / "extension_info.txt"
        if not manifest_path.is_file():
            raise ExtensionLoadError(
                f"Extension '{category}.{name}' is missing extension_info.txt."
            )
        manifest = self._read_manifest(manifest_path)

        if manifest.get("name") != name:
            raise ExtensionLoadError("The manifest name must match the extension folder name.")
        if not manifest.get("version"):
            raise ExtensionLoadError("The extension manifest needs a version.")

        golt_path = self._entry_path(folder, manifest.get("golt_entry"), ".golt", "golt_entry")
        python_path = self._entry_path(folder, manifest.get("python_entry"), ".py", "python_entry")
        if golt_path is None and python_path is None:
            raise ExtensionLoadError("An extension needs golt_entry, python_entry, or both.")

        # A hybrid extension may provide both entry files under one namespace.
        # Parse the GOLT file before executing any Python extension code.
        golt_functions = self._load_golt(golt_path) if golt_path else []
        python_functions = self._load_python(python_path, category, name) if python_path else {}

        all_names = set(python_functions)
        for function in golt_functions:
            function_name = function["name"]
            if function_name in all_names:
                raise ExtensionLoadError(
                    f"Function '{function_name}' is defined in both Python and GOLT."
                )
            all_names.add(function_name)

        loaded = LoadedExtension(category, name, python_functions, golt_functions)
        self.loaded[key] = loaded
        return loaded

    def _read_manifest(self, manifest_path):
        """Read simple key = value settings; no executable manifest code."""
        settings = {}
        for line_number, raw_line in enumerate(
            manifest_path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            line = raw_line.strip()
            if not line or line.startswith("--"):
                continue
            if "=" not in line:
                raise ExtensionLoadError(
                    f"Manifest line {line_number} must use key = value."
                )
            key, value = (part.strip() for part in line.split("=", 1))
            if key not in self.ALLOWED_KEYS:
                raise ExtensionLoadError(f"Unknown manifest setting '{key}'.")
            if key in settings:
                raise ExtensionLoadError(f"Manifest setting '{key}' appears more than once.")
            if not value:
                raise ExtensionLoadError(f"Manifest setting '{key}' cannot be empty.")
            settings[key] = value
        return settings

    def _entry_path(self, folder, relative_name, required_suffix, setting_name):
        if relative_name is None:
            return None
        relative_path = Path(relative_name)
        if relative_path.is_absolute() or ".." in relative_path.parts:
            raise ExtensionLoadError(f"{setting_name} must stay inside the extension folder.")
        entry_path = (folder / relative_path).resolve()
        if not entry_path.is_relative_to(folder):
            raise ExtensionLoadError(f"{setting_name} must stay inside the extension folder.")
        if entry_path.suffix.lower() != required_suffix:
            raise ExtensionLoadError(f"{setting_name} must point to a {required_suffix} file.")
        if not entry_path.is_file():
            raise ExtensionLoadError(f"Extension entry file '{relative_name}' was not found.")
        return entry_path

    def _load_python(self, python_path, category, name):
        """Load Python code and collect functions returned by register()."""
        module_name = f"golt_extension_{category}_{name}"
        # Treat the entry file as a package so it can import sibling helper files.
        spec = importlib.util.spec_from_file_location(
            module_name,
            python_path,
            submodule_search_locations=[str(python_path.parent)],
        )
        if spec is None or spec.loader is None:
            raise ExtensionLoadError("Could not create a Python extension loader.")

        module = importlib.util.module_from_spec(spec)
        # Python extensions are real Python code, so loading one executes it.
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
            register = getattr(module, "register", None)
            if not callable(register):
                raise ExtensionLoadError("Python extensions must define register().")
            functions = register()
        except ExtensionLoadError:
            raise
        except Exception as error:
            raise ExtensionLoadError(f"Python extension failed to load: {error}") from error

        if not isinstance(functions, dict):
            raise ExtensionLoadError("register() must return a dictionary of function names and functions.")

        for function_name, function in functions.items():
            if not isinstance(function_name, str) or not self.FUNCTION_PATTERN.fullmatch(function_name):
                raise ExtensionLoadError("Python extension function names must be valid identifiers.")
            if not callable(function):
                raise ExtensionLoadError(f"Python extension item '{function_name}' is not callable.")
        return functions

    def _load_golt(self, golt_path):
        """Parse a GOLT extension and require it to contain function definitions only."""
        # Local import avoids a circular import while executor.py imports this loader.
        from .executor import parse_program
        from .executor import ExecutorError

        try:
            program = parse_program(golt_path.read_text(encoding="utf-8"))
        except (ExecutorError, OSError) as error:
            raise ExtensionLoadError(f"GOLT extension could not be parsed: {error}") from error

        functions = []
        for node in program:
            if node["type"] != "function_def":
                raise ExtensionLoadError(
                    "A GOLT extension entry file may contain function definitions only."
                )
            functions.append(node)
        return functions
