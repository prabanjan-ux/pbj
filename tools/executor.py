from concurrent.futures import ThreadPoolExecutor, TimeoutError
from typing import Any

from .registry import ToolRegistry
from .permission import PermissionManager


class ToolExecutor:

    def __init__(self, registry: ToolRegistry):

        self.registry = registry
        self.permission_manager = PermissionManager()

    # ======================================================
    # 1. EXECUTE TOOL
    # ======================================================

    def execute(
        self,
        tool_name: str,
        arguments: dict,
        user_confirmed: bool = False,
        restricted_approved: bool = False
    ) -> dict:

        # --------------------------------------------------
        # CHECK TOOL EXISTENCE
        # --------------------------------------------------

        if not self.registry.exists(tool_name):

            return self._error(
                tool_name,
                "Unknown tool."
            )

        definition = self.registry.get_definition(tool_name)
        handler = self.registry.get_handler(tool_name)

        # --------------------------------------------------
        # VALIDATE ARGUMENTS
        # --------------------------------------------------

        validation = self._validate_arguments(
            definition.parameters,
            arguments
        )

        if not validation["valid"]:

            return self._error(
                tool_name,
                validation["message"]
            )

        # --------------------------------------------------
        # CHECK PERMISSIONS
        # --------------------------------------------------

        permission_result = self.permission_manager.check_permission(
            permission=definition.permission,
            user_confirmed=user_confirmed,
            restricted_approved=restricted_approved
        )

        if not permission_result.allowed:

            return {
                "success": False,
                "tool": tool_name,
                "requires_confirmation": (
                    permission_result.requires_confirmation
                ),
                "message": permission_result.message
            }

        # --------------------------------------------------
        # EXECUTE HANDLER
        # --------------------------------------------------

        return self._run_handler(
            tool_name=tool_name,
            handler=handler,
            arguments=arguments,
            timeout=definition.timeout
        )

    # ======================================================
    # 2. ARGUMENT VALIDATION
    # ======================================================

    def _validate_arguments(
        self,
        schema: dict,
        arguments: dict
    ) -> dict:

        if not isinstance(arguments, dict):

            return {
                "valid": False,
                "message": "Arguments must be a dictionary."
            }

        properties = schema.get("properties", {})
        required = schema.get("required", [])

        # Check missing arguments
        missing = set(required) - set(arguments)

        if missing:

            return {
                "valid": False,
                "message": f"Missing required arguments: {list(missing)}"
            }

        # Check unexpected arguments
        if schema.get("additionalProperties") is False:

            unexpected = set(arguments) - set(properties)

            if unexpected:

                return {
                    "valid": False,
                    "message": f"Unexpected arguments: {list(unexpected)}"
                }

        # Check argument types
        for name, value in arguments.items():

            if name not in properties:
                continue

            expected_type = properties[name].get("type")

            if not self._check_type(value, expected_type):

                return {
                    "valid": False,
                    "message": (
                        f"Invalid type for '{name}'. "
                        f"Expected {expected_type}."
                    )
                }

        return {
            "valid": True,
            "message": "Arguments validated."
        }

    # ======================================================
    # 3. TYPE VALIDATION
    # ======================================================

    def _check_type(
        self,
        value: Any,
        expected_type: str
    ) -> bool:

        if expected_type == "string":
            return isinstance(value, str)

        if expected_type == "integer":
            return isinstance(value, int) and not isinstance(value, bool)

        if expected_type == "number":
            return (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
            )

        if expected_type == "boolean":
            return isinstance(value, bool)

        if expected_type == "array":
            return isinstance(value, list)

        if expected_type == "object":
            return isinstance(value, dict)

        if expected_type == "null":
            return value is None

        return False

    # ======================================================
    # 4. HANDLER EXECUTION
    # ======================================================

    def _run_handler(self,tool_name: str,handler,arguments: dict,timeout: int) -> dict:

        executor = ThreadPoolExecutor(max_workers=1)

        future = executor.submit(handler,**arguments)

        try:

            result = future.result(timeout=timeout)
            executor.shutdown(wait=False)

            # Check handler result
            if isinstance(result, dict):

                if result.get("success") is False:

                    return {
                        "success": False,
                        "tool": tool_name,
                        "result": result
                    }

            return {
                "success": True,
                "tool": tool_name,
                "result": result
            }

        except TimeoutError:

            future.cancel()
            executor.shutdown(
                wait=False,
                cancel_futures=True
            )

            return self._error(
                tool_name,
                f"Execution timed out after {timeout} seconds."
            )

        except Exception as e:

            executor.shutdown(wait=False)

            return self._error(
                tool_name,
                str(e)
            )

    # ======================================================
    # 5. ERROR RESPONSE
    # ======================================================

    def _error(self,tool_name: str,message: str) -> dict:

        return {
            "success": False,
            "tool": tool_name,
            "message": message
        }