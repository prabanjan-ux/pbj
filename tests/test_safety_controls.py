import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.acting_lock import ActingLock, ActingLockError
from tools.cancellation import CancellationToken
from tools.definitions import ToolDefinition
from tools.executor import ToolExecutor
from tools.registry import ToolRegistry
from ai.chat_engine import ChatEngine


def definition(name, permission="automatic", properties=None, required=()):
    return ToolDefinition(
        name=name,
        description=f"Test {name}",
        permission=permission,
        parameters={
            "type": "object",
            "properties": properties or {},
            "required": list(required),
            "additionalProperties": False,
        },
    )


class SafetyControlsTests(unittest.TestCase):
    def setUp(self):
        self.registry = ToolRegistry()

    def test_destructive_tool_requires_callback_even_when_preconfirmed(self):
        calls = []
        self.registry.register(
            definition("delete_item", properties={"path": {"type": "string"}}, required=("path",)),
            lambda path: calls.append(path) or {"success": True},
        )
        executor = ToolExecutor(
            self.registry,
            confirmation_callback=lambda _definition, _arguments: False,
        )

        result = executor.execute(
            "delete_item",
            {"path": "/tmp/item"},
            user_confirmed=True,
        )

        self.assertTrue(result["requires_confirmation"])
        self.assertEqual(calls, [])

    def test_positive_confirmation_allows_destructive_tool(self):
        with tempfile.TemporaryDirectory() as directory:
            self.registry.register(
                definition("delete_item", properties={"path": {"type": "string"}}, required=("path",)),
                lambda path: {"success": True, "path": path},
            )
            executor = ToolExecutor(
                self.registry,
                confirmation_callback=lambda _definition, _arguments: True,
                acting_lock=ActingLock(Path(directory) / "acting.lock"),
            )

            result = executor.execute("delete_item", {"path": "/tmp/item"})

            self.assertTrue(result["success"])

    def test_confirmation_permission_ignores_caller_confirmation_flag(self):
        calls = []
        confirmations = []
        self.registry.register(
            definition(
                "write_item",
                permission="confirmation",
                properties={"path": {"type": "string"}},
                required=("path",),
            ),
            lambda path: calls.append(path) or {"success": True},
        )
        executor = ToolExecutor(
            self.registry,
            confirmation_callback=lambda tool, arguments: confirmations.append(
                (tool.name, arguments.copy())
            ) or False,
        )

        result = executor.execute(
            "write_item",
            {"path": "notes.txt"},
            user_confirmed=True,
        )

        self.assertFalse(result["success"])
        self.assertTrue(result["requires_confirmation"])
        self.assertEqual(confirmations, [("write_item", {"path": "notes.txt"})])
        self.assertEqual(calls, [])

    def test_schema_enum_and_numeric_bounds_are_checked_before_confirmation(self):
        confirmations = []
        calls = []
        self.registry.register(
            definition(
                "bounded_action",
                permission="confirmation",
                properties={
                    "mode": {
                        "type": "string",
                        "enum": ["safe", "apply"],
                    },
                    "count": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 3,
                    },
                },
                required=("mode", "count"),
            ),
            lambda **arguments: calls.append(arguments) or {"success": True},
        )
        executor = ToolExecutor(
            self.registry,
            confirmation_callback=lambda tool, arguments: confirmations.append(
                (tool.name, arguments.copy())
            ) or True,
        )

        invalid_enum = executor.execute(
            "bounded_action",
            {"mode": "unknown", "count": 2},
        )
        invalid_bound = executor.execute(
            "bounded_action",
            {"mode": "safe", "count": 4},
        )

        self.assertFalse(invalid_enum["success"])
        self.assertFalse(invalid_bound["success"])
        self.assertEqual(confirmations, [])
        self.assertEqual(calls, [])

    def test_each_confirmation_approves_only_one_invocation(self):
        with tempfile.TemporaryDirectory() as directory:
            confirmations = []
            calls = []
            self.registry.register(
                definition(
                    "confirm_action",
                    permission="confirmation",
                ),
                lambda: calls.append(True) or {"success": True},
            )
            executor = ToolExecutor(
                self.registry,
                confirmation_callback=lambda _tool, _arguments: confirmations.append(
                    True
                ) or True,
                acting_lock=ActingLock(Path(directory) / "acting.lock"),
            )

            self.assertTrue(executor.execute("confirm_action", {})["success"])
            self.assertTrue(executor.execute("confirm_action", {})["success"])

            self.assertEqual(len(confirmations), 2)
            self.assertEqual(len(calls), 2)

    def test_keyboard_submit_close_and_delete_keys_need_confirmation(self):
        calls = []
        self.registry.register(
            definition(
                "press_key",
                properties={"key": {"type": "string"}},
                required=("key",),
            ),
            lambda key: calls.append(key) or {"success": True},
        )
        self.registry.register(
            definition(
                "hotkey",
                properties={"keys": {"type": "array"}},
                required=("keys",),
            ),
            lambda keys: calls.append(keys) or {"success": True},
        )
        executor = ToolExecutor(
            self.registry,
            confirmation_callback=lambda _definition, _arguments: False,
        )

        press_result = executor.execute("press_key", {"key": "enter"})
        hotkey_result = executor.execute(
            "hotkey",
            {"keys": ["alt", "f4"]},
        )

        self.assertTrue(press_result["requires_confirmation"])
        self.assertTrue(hotkey_result["requires_confirmation"])
        self.assertEqual(calls, [])

    def test_closing_and_deleting_shortcuts_require_confirmation(self):
        self.registry.register(
            definition("hotkey", properties={"keys": {"type": "array"}}, required=("keys",)),
            lambda keys: self.fail("Denied shortcut must not execute."),
        )
        executor = ToolExecutor(
            self.registry,
            confirmation_callback=lambda _definition, _arguments: False,
        )

        for keys in (
            ["ctrl", "f4"],
            ["ctrl", "shift", "w"],
            ["ctrl", "x"],
            ["ctrl", "enter"],
        ):
            with self.subTest(keys=keys):
                result = executor.execute("hotkey", {"keys": keys})
                self.assertTrue(result["requires_confirmation"])

    def test_chat_confirmation_displays_exact_arguments_and_waits_for_yes(self):
        action = definition(
            "delete_item",
            properties={"path": {"type": "string"}},
            required=("path",),
        )
        arguments = {"path": "notes.txt"}

        with patch("builtins.print") as print_mock, patch(
            "builtins.input",
            return_value="yes",
        ) as input_mock:
            confirmed = ChatEngine._confirm_tool_execution(action, arguments)

        self.assertTrue(confirmed)
        input_mock.assert_called_once_with("Allow this action? [y/N]: ")
        printed_text = "\n".join(
            str(call.args[0]) for call in print_mock.call_args_list
        )
        self.assertIn("delete_item", printed_text)
        self.assertIn(repr(arguments), printed_text)

    def test_restricted_tool_stays_denied_without_restricted_approval(self):
        calls = []
        self.registry.register(
            definition("terminate_process", permission="restricted", properties={"pid": {"type": "integer"}}, required=("pid",)),
            lambda pid: calls.append(pid) or {"success": True},
        )
        executor = ToolExecutor(
            self.registry,
            confirmation_callback=lambda _definition, _arguments: True,
        )

        result = executor.execute(
            "terminate_process",
            {"pid": 123},
            user_confirmed=True,
        )

        self.assertFalse(result["success"])
        self.assertEqual(calls, [])

    def test_organize_preview_does_not_prompt(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            self.registry.register(
                definition(
                    "organize_directory",
                    permission="confirmation",
                    properties={
                        "path": {"type": "string"},
                        "preview_only": {"type": "boolean"},
                    },
                    required=("path", "preview_only"),
                ),
                lambda **arguments: calls.append(arguments) or {"success": True},
            )
            executor = ToolExecutor(
                self.registry,
                confirmation_callback=lambda _definition, _arguments: self.fail(
                    "Preview should not ask for confirmation."
                ),
                acting_lock=ActingLock(Path(directory) / "acting.lock"),
            )

            result = executor.execute(
                "organize_directory",
                {"path": "/tmp", "preview_only": True},
            )

            self.assertTrue(result["success"])
            self.assertEqual(len(calls), 1)

    def test_cancelled_token_prevents_handler_execution(self):
        calls = []
        self.registry.register(
            definition("read_tool"),
            lambda: calls.append(True),
        )
        token = CancellationToken()
        token.cancel()
        executor = ToolExecutor(self.registry)

        result = executor.execute("read_tool", {}, cancellation_token=token)

        self.assertFalse(result["success"])
        self.assertEqual(calls, [])

    def test_acting_lock_rejects_another_holder_until_released(self):
        with tempfile.TemporaryDirectory() as directory:
            lock_path = Path(directory) / "acting.lock"
            first = ActingLock(lock_path)
            second = ActingLock(lock_path)
            lease = first.acquire()
            try:
                with self.assertRaises(ActingLockError):
                    second.acquire()
            finally:
                lease.release()

            second_lease = second.acquire()
            second_lease.release()

    def test_typing_stops_between_chunks_when_cancelled(self):
        from tools.windows import keyboard

        with patch.object(
            keyboard,
            "action_cancelled",
            side_effect=(False, True),
        ), patch.object(keyboard.pyautogui, "write") as write:
            result = keyboard.type_text("0123456789")

        self.assertFalse(result["success"])
        write.assert_called_once_with("01234567", interval=0.03)

    def test_cancelled_drag_releases_held_mouse_button(self):
        from tools.windows import mouse

        with patch.object(
            mouse,
            "action_cancelled",
            side_effect=(False, False, True),
        ), patch.object(mouse.pyautogui, "moveTo"), patch.object(
            mouse.pyautogui,
            "mouseDown",
        ) as mouse_down, patch.object(mouse.pyautogui, "mouseUp") as mouse_up, patch.object(
            mouse,
            "wait_or_cancel",
            return_value=False,
        ):
            result = mouse.drag_mouse(0, 0, 10, 10, duration=0.1)

        self.assertFalse(result["success"])
        mouse_down.assert_called_once_with(button="left")
        mouse_up.assert_called_once_with(button="left")


if __name__ == "__main__":
    unittest.main()
