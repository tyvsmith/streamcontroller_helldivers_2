"""The feature delegates execution to the installed upstream adapter."""
import importlib
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from .package_loader import plugin_module

execution = importlib.import_module(plugin_module('stratagem_execution'))


class ExecutionTests(unittest.TestCase):
    def test_forwards_assignment_and_guard_to_runtime(self):
        runtime = Mock()
        plugin = SimpleNamespace(upstream_runtime=runtime)
        sequence = ['UP', 'DOWN']
        guard = Mock(return_value=True)
        runtime.execute.return_value = True
        self.assertTrue(execution.execute_stratagem(plugin, 'Test', sequence, guard=guard))
        runtime.execute.assert_called_once_with('Test', sequence, guard=guard)
        guard.assert_not_called()

    def test_preserves_runtime_rejection(self):
        runtime = Mock()
        runtime.execute.return_value = False
        self.assertFalse(execution.execute_stratagem(
            SimpleNamespace(upstream_runtime=runtime), 'Test', ['UP']))
        runtime.execute.assert_called_once_with('Test', ['UP'], guard=None)
