import unittest
from unittest.mock import patch

from agent.agents.runtime import AgentRuntime, ModelCallLimitExceeded
from agent.agents.worker import WorkerAgent
from agent.agents.specs import WORKER_BY_TOOL, WORKERS
from agent.agents.planner import PlannerAgent
from agent.agents.runtime import InvalidAgentResponse
from agent.agents.results import observation_text
from agent.state import AgentState
from tests.agent_fakes import ScriptedAgentClient, TestChatEngine
from tools.permission import PermissionManager


class AgentOrchestrationTests(unittest.TestCase):
    def test_system_observations_are_human_readable(self):
        memory_text = observation_text({
            "tool_name": "get_memory_info",
            "result": {
                "success": True,
                "result": {
                    "ram": {
                        "total_gb": 16,
                        "available_gb": 4.25,
                        "usage_percent": 73.4,
                    }
                },
            },
        })
        cpu_text = observation_text({
            "tool_name": "get_cpu_usage",
            "result": {
                "success": True,
                "result": {
                    "cpu_usage_percent": 12.5,
                    "logical_cores": 16,
                    "temperature": "Not available",
                }
            },
        })

        self.assertIn("4.25 GB available", memory_text)
        self.assertIn("16 logical cores", cpu_text)

    def test_system_information_observation_is_human_readable(self):
        text = observation_text({
            "tool_name": "get_system_info",
            "result": {
                "success": True,
                "result": {
                    "operating_system": "Windows",
                    "os_release": "10",
                    "architecture": "64bit",
                    "hostname": "Prabanjan",
                    "processor": "Intel64 Family 6",
                    "python_version": "3.11.9",
                    "uptime": "2:11:22",
                },
            },
        })

        self.assertIn("System: Windows 10", text)
        self.assertIn("Computer: Prabanjan", text)
        self.assertIn("Python: 3.11.9", text)

    def test_desktop_text_file_request_bypasses_missing_path_clarification(self):
        plan = PlannerAgent._desktop_text_file_plan(
            "Create a text file named todo.txt on my Desktop"
        )

        self.assertIsNotNone(plan)
        self.assertEqual(plan.type, "plan")
        self.assertEqual(plan.steps[0].agent, "file_changes")
        self.assertEqual(plan.steps[0].uses, ("create_file",))

    def test_every_registered_tool_has_exactly_one_worker(self):
        engine = TestChatEngine(ScriptedAgentClient(reply="Hello."))
        try:
            definitions = engine.tool_manager.get_available_tools()
            registered = {definition.name for definition in definitions}
            for definition in definitions:
                self.assertFalse(
                    engine.executor._validate_arguments(
                        definition.parameters,
                        {"__unregistered_argument__": True},
                    )["valid"],
                    definition.name,
                )
                permission = PermissionManager().check_permission(
                    definition.permission,
                )
                self.assertEqual(
                    permission.allowed,
                    definition.permission == "automatic",
                    definition.name,
                )
        finally:
            engine.close()

        self.assertEqual(registered, set(WORKER_BY_TOOL))
        self.assertLessEqual(max(len(worker.tools) for worker in WORKERS), 12)

    def test_neural_network_question_is_plain_chat(self):
        client = ScriptedAgentClient(
            reply="A neural network learns patterns from examples."
        )
        engine = TestChatEngine(client)
        try:
            response = engine.send_message(
                "chat",
                "What is a neural network?",
            )
        finally:
            engine.close()

        self.assertIn("neural network", response)
        self.assertEqual(len(client.calls), 1)
        self.assertIsNone(client.calls[0]["tools"])

    def test_python_learning_question_is_not_treated_as_an_app_launch(self):
        client = ScriptedAgentClient(
            reply="Start with variables, conditionals, loops, and small programs."
        )
        engine = TestChatEngine(client)
        try:
            response = engine.send_message(
                "learning",
                "How do I start learning Python?",
            )
        finally:
            engine.close()

        self.assertIn("variables", response)
        self.assertEqual(len(client.calls), 1)

    def test_battery_question_calls_system_worker(self):
        client = ScriptedAgentClient(tool_calls=[{
            "tool_name": "get_battery_info",
            "arguments": {},
        }])
        with patch(
            "tools.system.monitoring.get_battery_info",
            return_value={
                "success": True,
                "available": True,
                "percentage": 82,
                "charging": False,
            },
        ) as battery:
            engine = TestChatEngine(client)
            try:
                response = engine.send_message("battery", "How much battery do I have?")
            finally:
                engine.close()

        self.assertIn("82%", response)
        battery.assert_called_once_with()
        self.assertEqual(
            [tool["function"]["name"] for tool in client.calls[1]["tools"]],
            ["get_battery_info"],
        )

    def test_process_request_uses_apps_and_processes_worker(self):
        client = ScriptedAgentClient(tool_calls=[{
            "tool_name": "list_processes",
            "arguments": {},
        }])
        engine = None
        with patch(
            "tools.windows.processes.list_processes",
            return_value={"success": True, "processes": []},
        ) as list_processes:
            try:
                engine = TestChatEngine(client)
                response = engine.send_message("process", "List running processes.")
            finally:
                if engine:
                    engine.close()

        self.assertIn("list_processes", response)
        list_processes.assert_called_once_with()
        self.assertEqual(
            [tool["function"]["name"] for tool in client.calls[1]["tools"]],
            ["list_processes"],
        )

    def test_open_chrome_then_search_youtube_for_lofi(self):
        client = ScriptedAgentClient(
            tool_calls=[
                {
                    "tool_name": "launch_application",
                    "arguments": {"app_name": "Chrome"},
                },
                {
                    "tool_name": "open_website",
                    "arguments": {
                        "browser": "chrome",
                        "site": "youtube",
                        "query": "lofi",
                    },
                },
            ],
            plan={
                "type": "plan",
                "text": "",
                "steps": [
                    {
                        "agent": "apps_processes",
                        "goal": "Open Chrome.",
                        "uses": ["launch_application"],
                    },
                    {
                        "agent": "browser",
                        "goal": "Search YouTube for lofi in Chrome.",
                        "uses": ["open_website"],
                    },
                ],
            },
        )
        engine = None
        with patch(
            "tools.windows.applications.launch_application",
            return_value={"success": True, "message": "Opened Chrome."},
        ) as launch, patch(
            "tools.browser.foundation.open_website",
            return_value={"success": True, "message": "Opened YouTube search."},
        ) as open_website:
            try:
                engine = TestChatEngine(client)
                response = engine.send_message(
                    "open",
                    "open chrome and search youtube for lofi",
                )
            finally:
                if engine:
                    engine.close()

        self.assertIn("open_website", response)
        launch.assert_called_once()
        open_website.assert_called_once_with(
            browser="chrome",
            site="youtube",
            query="lofi",
        )
        self.assertEqual(
            [tool["function"]["name"] for tool in client.calls[1]["tools"]],
            ["launch_application"],
        )
        self.assertEqual(
            [tool["function"]["name"] for tool in client.calls[2]["tools"]],
            ["open_website"],
        )

    def test_open_edge_and_go_to_youtube(self):
        client = ScriptedAgentClient(
            tool_calls=[
                {
                    "tool_name": "launch_application",
                    "arguments": {"app_name": "Edge"},
                },
                {
                    "tool_name": "open_website",
                    "arguments": {
                        "browser": "edge",
                        "site": "youtube",
                    },
                },
            ],
            plan={
                "type": "plan",
                "text": "",
                "steps": [
                    {
                        "agent": "apps_processes",
                        "goal": "Open Edge.",
                        "uses": ["launch_application"],
                    },
                    {
                        "agent": "browser",
                        "goal": "Open YouTube in Edge.",
                        "uses": ["open_website"],
                    },
                ],
            },
        )
        engine = None
        with patch(
            "tools.windows.applications.launch_application",
            return_value={"success": True, "message": "Opened Edge."},
        ), patch(
            "tools.browser.foundation.open_website",
            return_value={"success": True, "message": "Opened YouTube."},
        ) as open_website:
            try:
                engine = TestChatEngine(client)
                response = engine.send_message(
                    "open",
                    "open edge and go to youtube",
                )
            finally:
                if engine:
                    engine.close()

        self.assertIn("open_website", response)
        open_website.assert_called_once_with(browser="edge", site="youtube")

    def test_planner_rejects_bad_json_without_executing_tools(self):
        client = ScriptedAgentClient(plan="not json")
        engine = TestChatEngine(client)
        try:
            response = engine.send_message("invalid", "open Chrome")
        finally:
            engine.close()

        self.assertEqual(response, "I'm having trouble processing your request.")
        self.assertEqual(len(client.calls), 1)

    def test_planner_accepts_json_surrounded_by_model_text(self):
        plan = PlannerAgent.parse_plan(
            'Here is the plan:\n'
            '```json\n'
            '{"type":"reply","text":"A neural network learns patterns.","steps":[]}\n'
            '```'
        )

        self.assertEqual(plan.type, "reply")
        self.assertEqual(plan.text, "A neural network learns patterns.")

    def test_planner_rejects_tool_owned_by_another_worker(self):
        with self.assertRaises(InvalidAgentResponse):
            PlannerAgent.parse_plan(
                '{"type":"plan","text":"","steps":[{"agent":"system",'
                '"goal":"Open Chrome.","uses":["launch_application"]}]}'
            )

    def test_decision_agent_can_replan_after_a_failed_step(self):
        client = ScriptedAgentClient(
            tool_calls=[
                {
                    "tool_name": "read_file",
                    "arguments": {"path": "missing.txt"},
                },
                {
                    "tool_name": "list_directory",
                    "arguments": {"path": "Documents"},
                },
            ],
            plan={
                "type": "plan",
                "text": "",
                "steps": [{
                    "agent": "file_reading",
                    "goal": "Read the requested file.",
                    "uses": ["read_file"],
                }],
            },
            model_responses=[{
                "decision": "replan",
                "text": "",
                "steps": [{
                    "agent": "file_reading",
                    "goal": "List Documents to find the file.",
                    "uses": ["list_directory"],
                }],
            }],
        )
        engine = None
        with patch(
            "tools.files.manager.read_file",
            return_value={"success": False, "message": "File not found."},
        ), patch(
            "tools.files.manager.list_directory",
            return_value={"success": True, "path": "Documents", "items": []},
        ) as list_directory:
            try:
                engine = TestChatEngine(client)
                response = engine.send_message("replan", "Find my missing file.")
            finally:
                if engine:
                    engine.close()

        self.assertIn("list_directory", response)
        list_directory.assert_called_once_with(path="Documents")
        self.assertEqual(len(client.calls), 4)

    def test_decision_agent_can_ask_after_an_unclear_failure(self):
        client = ScriptedAgentClient(
            tool_calls=[{
                "tool_name": "launch_application",
                "arguments": {"app_name": "Unlisted App"},
            }],
            plan={
                "type": "plan",
                "text": "",
                "steps": [{
                    "agent": "apps_processes",
                    "goal": "Open the named app.",
                    "uses": ["launch_application"],
                }],
            },
            model_responses=[{
                "decision": "ask",
                "text": "Which application did you mean?",
                "steps": [],
            }],
        )
        engine = None
        with patch(
            "tools.windows.applications.launch_application",
            return_value={
                "success": False,
                "message": "App is not installed.",
            },
        ):
            try:
                engine = TestChatEngine(client)
                response = engine.send_message("ask", "Open Unlisted App.")
            finally:
                if engine:
                    engine.close()

        self.assertEqual(response, "Which application did you mean?")
        self.assertEqual(len(client.calls), 3)

    def test_model_call_limit_stops_before_provider_call(self):
        class Client:
            def chat_with_tools(self, *args, **kwargs):
                raise AssertionError("Provider must not be called.")

        state = AgentState(user_input="request", model_calls=6)
        runtime = AgentRuntime(Client(), state, None)

        with self.assertRaises(ModelCallLimitExceeded):
            runtime.call([], tools=None, provider_order=["ollama"])

    def test_worker_stops_repeated_identical_calls(self):
        client = ScriptedAgentClient(tool_calls=[
            {"tool_name": "get_battery_info", "arguments": {}},
            {"tool_name": "get_battery_info", "arguments": {}},
        ])
        engine = None
        with patch(
            "tools.system.monitoring.get_battery_info",
            return_value={"success": True, "percentage": 82},
        ) as battery:
            engine = TestChatEngine(client)
            state = AgentState(user_input="Check the battery.")
            worker = WorkerAgent(
                AgentRuntime(client, state, None),
                engine.registry,
                engine.executor,
                [{"role": "user", "content": state.user_input}],
            )
            try:
                result = worker.run(
                    "system",
                    "Check the battery.",
                    ("get_battery_info",),
                )
            finally:
                engine.close()

        battery.assert_called_once_with()
        self.assertEqual(state.actions, 1)
        self.assertTrue(result.observations[0]["result"]["success"])
        self.assertFalse(result.observations[1]["result"]["success"])


if __name__ == "__main__":
    unittest.main()
