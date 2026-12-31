import unittest
from unittest.mock import patch

from tests.agent_fakes import ScriptedAgentClient, TestChatEngine as ChatEngine


class MouseChatIntegrationTests(unittest.TestCase):
    def test_mouse_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=ScriptedAgentClient(reply="Hello."))
        try:
            for name in (
                "move_mouse",
                "click_mouse",
                "double_click",
                "right_click",
                "scroll_mouse",
                "drag_mouse",
                "get_mouse_position",
            ):
                self.assertTrue(engine.tool_manager.tool_exists(name), name)
        finally:
            engine.close()

    def _run_action(self, prompt, tool_name, arguments, result):
        client = ScriptedAgentClient(tool_calls=[{
            "tool_name": tool_name,
            "arguments": arguments,
        }])
        engine = None
        with patch(
            f"tools.windows.mouse.{tool_name}",
            return_value=result,
        ) as handler, patch("builtins.input", return_value="yes"):
            try:
                engine = ChatEngine(client=client)
                response = engine.send_message("mouse", prompt)
            finally:
                if engine:
                    engine.close()
        return handler, response

    def test_coordinate_click_is_dispatched(self):
        click, response = self._run_action(
            "Click at (30, 40)",
            "click_mouse",
            {"x": 30, "y": 40},
            {"success": True, "message": "Left click completed."},
        )

        self.assertIn("click_mouse", response)
        click.assert_called_once_with(x=30, y=40)

    def test_mouse_move_prompt_passes_coordinates(self):
        move, response = self._run_action(
            "Move the mouse to 100, 200",
            "move_mouse",
            {"x": 100, "y": 200},
            {"success": True, "message": "Mouse moved."},
        )

        self.assertIn("move_mouse", response)
        move.assert_called_once_with(x=100, y=200)

    def test_scroll_prompt_passes_direction_and_amount(self):
        scroll, response = self._run_action(
            "Scroll down by 5 units",
            "scroll_mouse",
            {"direction": "down", "amount": 5},
            {"success": True, "message": "Scrolled down."},
        )

        self.assertIn("scroll_mouse", response)
        scroll.assert_called_once_with(direction="down", amount=5)

    def test_position_prompt_dispatches_position_tool(self):
        position, response = self._run_action(
            "Where is my mouse pointer?",
            "get_mouse_position",
            {},
            {"success": True, "x": 1, "y": 2},
        )

        self.assertIn("get_mouse_position", response)
        position.assert_called_once_with()

    def test_drag_uses_only_provided_coordinates(self):
        drag, response = self._run_action(
            "Drag from (1, 2) to (30, 40)",
            "drag_mouse",
            {"start_x": 1, "start_y": 2, "end_x": 30, "end_y": 40},
            {"success": True, "message": "Mouse dragged."},
        )

        self.assertIn("drag_mouse", response)
        drag.assert_called_once_with(
            start_x=1,
            start_y=2,
            end_x=30,
            end_y=40,
        )


if __name__ == "__main__":
    unittest.main()
