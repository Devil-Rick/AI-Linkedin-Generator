"""Regression coverage for environment discovery after the package move."""
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


class EnvironmentPathTests(unittest.TestCase):
    def test_dotenv_path_is_independent_of_working_directory(self):
        root = Path(__file__).resolve().parents[2]
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                with patch("dotenv.load_dotenv") as loader:
                    runpy.run_path(str(root / "backend/core/config.py"))
                loader.assert_called_once_with(root / ".env", override=False)
            finally:
                os.chdir(previous)
