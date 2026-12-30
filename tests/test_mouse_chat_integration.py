import unittest
from unittest.mock import patch

from agent.agent_loop import AgentLoop
from ai.chat_engine import ChatEngine
from config import OLLAMA_MODEL


class MouseOllamaClient:
    model = OLLAMA_MODEL

    def __init__(self):
        self.calls = []
        self.closed = False

    def chat_with_tools(self, messages, tools, model, tool_choice=None):
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "model": model,
                "tool_choice": tool_choice,
            }
        )
        if len(self.calls) == 1:
            return {
                "message": {
                    "role": "assistant",
                    "content": "I couldn't select a mouse tool.",
                }
            }
        return {
            "message": {
                "role": "assistant",
                "content": "Mouse request completed.",
            }
        }

    def close(self):
        self.closed = True


class MouseChatIntegrationTests(unittest.TestCase):
    def _run_prompt(self, prompt, handler_name, result):
        client = MouseOllamaClient()
        engine = None
        try:
            with patch(
                f"tools.windows.mouse.{handler_name}",
                return_value=result,
            ) as handler, patch("builtins.input", return_value="yes"):
                engine = ChatEngine(client=client)
                response = engine.send_message("mouse", prompt)
        finally:
            if engine is not None:
                engine.close()
        return client, handler, response

    def test_mouse_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=MouseOllamaClient())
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
                self.assertTrue(engine.tool_manager.tool_exists(name))
        finally:
            engine.close()

    def test_coordinate_click_is_dispatched_with_confirmation(self):
        client, click, response = self._run_prompt(
            "Click at (30, 40)",
            "click_mouse",
            {"success": True, "message": "Left click completed."},
        )

        self.assertEqual(response, "Mouse request completed.")
        click.assert_called_once_with(x=30, y=40)
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "click_mouse"},
            },
        )

    def test_move_mouse_prompt_dispatches_coordinates(self):
        client, move, response = self._run_prompt(
            "Move the mouse to 100, 200",
            "move_mouse",
            {"success": True, "message": "Mouse moved."},
        )

        self.assertEqual(response, "Mouse request completed.")
        move.assert_called_once_with(x=100, y=200)
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "move_mouse"},
            },
        )

    def test_scroll_prompt_dispatches_direction_and_amount(self):
        client, scroll, response = self._run_prompt(
            "Scroll down by 5 units",
            "scroll_mouse",
            {"success": True, "message": "Scrolled down."},
        )

        self.assertEqual(response, "Mouse request completed.")
        scroll.assert_called_once_with(direction="down", amount=5)
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "scroll_mouse"},
            },
        )

    def test_position_prompt_dispatches_position_tool(self):
        client, position, response = self._run_prompt(
            "Where is my mouse pointer?",
            "get_mouse_position",
            {"success": True, "x": 1, "y": 2},
        )

        self.assertEqual(response, "Mouse request completed.")
        position.assert_called_once_with()
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "get_mouse_position"},
            },
        )

    def test_mouse_intent_recognizes_double_click_and_drag(self):
        self.assertEqual(
            AgentLoop._extract_mouse_tool("Double-click"),
            ("double_click", {}),
        )
        self.assertEqual(
            AgentLoop._extract_mouse_tool(
                "Drag from (1, 2) to (30, 40)"
            ),
            (
                "drag_mouse",
                {
                    "start_x": 1,
                    "start_y": 2,
                    "end_x": 30,
                    "end_y": 40,
                },
            ),
        )

    def test_unrelated_mouse_mention_does_not_dispatch_tool(self):
        self.assertIsNone(
            AgentLoop._extract_mouse_tool("My mouse is new.")
        )


if __name__ == "__main__":
    unittest.main()
