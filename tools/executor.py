from concurrent.futures import ThreadPoolExecutor, TimeoutError
from contextlib import contextmanager
import json
import math
import threading
from typing import Any

from .registry import ToolRegistry
from .permission import PermissionManager
from .acting_lock import ActingLock, ActingLockError
from .cancellation import ActionCancelled, cancellation_scope


class _ActionSession:
    def __init__(self, acting_lock):
        self._acting_lock = acting_lock
        self._lease = None
        self._references = 1
        self._closed = False
        self._lock = threading.Lock()

    def acquire(self):
        with self._lock:
            if self._lease is None:
                self._lease = self._acting_lock.acquire()

    def retain(self):
        with self._lock:
            if self._lease is None or self._references == 0:
                raise RuntimeError("Cannot retain an inactive action session.")
            self._references += 1

    def release_reference(self):
        lease = None
        with self._lock:
            if self._references == 0:
                return
            self._references -= 1
            if self._references == 0:
                lease = self._lease
                self._lease = None
        if lease is not None:
            lease.release()

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
        self.release_reference()


class ToolExecutor:

    def __init__(
        self,
        registry: ToolRegistry,
        permission_manager: PermissionManager | None = None,
        confirmation_callback=None,
        acting_lock=None,
    ):

        self.registry = registry
        self.permission_manager = permission_manager or PermissionManager()
        self.confirmation_callback = confirmation_callback
        self.acting_lock = acting_lock or ActingLock()
        self._action_context = threading.local()
        self._handler_executor = ThreadPoolExecutor(max_workers=1)
        self._closed = False

    @contextmanager
    def action_session(self):
        existing = getattr(self._action_context, "session", None)
        if existing is not None:
            yield existing
            return

        session = _ActionSession(self.acting_lock)
        self._action_context.session = session
        try:
            yield session
        finally:
            session.close()
            self._action_context.session = None

    # ======================================================
    # 1. EXECUTE TOOL
    # ======================================================

    def execute(
        self,
        tool_name: str,
        arguments: dict,
        user_confirmed: bool = False,
        restricted_approved: bool = False,
        cancellation_token=None,
    ) -> dict:
        if self._closed:
            return self._error("", "Tool executor is closed.")

        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                return self._error(
                    tool_name,
                    "Arguments must be valid JSON or a dictionary.",
                )

        # --------------------------------------------------
        # CHECK TOOL EXISTENCE
        # --------------------------------------------------

        if not self.registry.exists(tool_name):

            return self._error(
                tool_name,
                "Unknown tool."
            )

        if cancellation_token and cancellation_token.cancelled:
            return self._error(tool_name, "Action stopped by user.")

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

        # A caller-supplied flag is not an explicit confirmation.
        user_confirmed = False

        # --------------------------------------------------
        # CHECK PERMISSIONS
        # --------------------------------------------------

        force_confirmation = self.permission_manager.always_requires_confirmation(
            tool_name,
            arguments,
        )
        if force_confirmation:
            if not self._confirm_execution(definition, arguments):
                return self._confirmation_required(tool_name)
            user_confirmed = True

        effective_permission = definition.permission
        if (
            tool_name == "organize_directory"
            and arguments.get("preview_only") is True
        ):
            effective_permission = "automatic"

        permission_result = self.permission_manager.check_permission(
            permission=effective_permission,
            user_confirmed=user_confirmed,
            restricted_approved=restricted_approved,
        )

        if not permission_result.allowed:
            if permission_result.requires_confirmation and self._confirm_execution(
                definition,
                arguments,
            ):
                permission_result = self.permission_manager.check_permission(
                    permission=effective_permission,
                    user_confirmed=True,
                    restricted_approved=restricted_approved,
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

        session = None
        own_session = False
        if not self.permission_manager.is_read_only(tool_name):
            session = getattr(self._action_context, "session", None)
            if session is None:
                session = _ActionSession(self.acting_lock)
                own_session = True
            try:
                session.acquire()
            except ActingLockError as error:
                if own_session:
                    session.close()
                return self._error(tool_name, str(error))

        # --------------------------------------------------
        # EXECUTE HANDLER
        # --------------------------------------------------

        try:
            return self._run_handler(
                tool_name=tool_name,
                handler=handler,
                arguments=arguments,
                timeout=definition.timeout,
                cancellation_token=cancellation_token,
                action_session=session,
            )
        finally:
            if own_session:
                session.close()

    def _confirm_execution(self, definition, arguments):
        if self.confirmation_callback is None:
            return False
        return bool(self.confirmation_callback(definition, arguments))

    @staticmethod
    def _confirmation_required(tool_name):
        return {
            "success": False,
            "tool": tool_name,
            "requires_confirmation": True,
            "message": "Explicit user confirmation is required.",
        }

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

        # Check argument values before permission checks or handler execution.
        for name, value in arguments.items():
            if name not in properties:
                continue
            error = self._validate_value(
                properties[name],
                value,
                name,
            )
            if error:
                return {"valid": False, "message": error}

        return {
            "valid": True,
            "message": "Arguments validated."
        }

    def _validate_value(
        self,
        schema: dict,
        value: Any,
        path: str,
    ) -> str | None:
        expected_type = schema.get("type")
        if not self._check_type(value, expected_type):
            return f"Invalid type for '{path}'. Expected {expected_type}."

        if "enum" in schema and value not in schema["enum"]:
            return f"Invalid value for '{path}'."

        if expected_type in {"integer", "number"}:
            if isinstance(value, float) and not math.isfinite(value):
                return f"'{path}' must be a finite number."
            if "minimum" in schema and value < schema["minimum"]:
                return f"'{path}' must be at least {schema['minimum']}."
            if "maximum" in schema and value > schema["maximum"]:
                return f"'{path}' must be at most {schema['maximum']}."

        if expected_type == "array":
            if len(value) < schema.get("minItems", 0):
                return f"'{path}' has too few items."
            if len(value) > schema.get("maxItems", float("inf")):
                return f"'{path}' has too many items."
            item_schema = schema.get("items")
            if isinstance(item_schema, dict):
                for index, item in enumerate(value):
                    error = self._validate_value(
                        item_schema,
                        item,
                        f"{path}[{index}]",
                    )
                    if error:
                        return error

        if expected_type == "object":
            nested_properties = schema.get("properties", {})
            missing = set(schema.get("required", [])) - set(value)
            if missing:
                return f"Missing required arguments in '{path}': {sorted(missing)}"
            if schema.get("additionalProperties") is False:
                unexpected = set(value) - set(nested_properties)
                if unexpected:
                    return f"Unexpected arguments in '{path}': {sorted(unexpected)}"
            for name, nested_value in value.items():
                if name in nested_properties:
                    error = self._validate_value(
                        nested_properties[name],
                        nested_value,
                        f"{path}.{name}",
                    )
                    if error:
                        return error
        return None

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

    def _run_handler(
        self,
        tool_name: str,
        handler,
        arguments: dict,
        timeout: int,
        cancellation_token=None,
        action_session=None,
    ) -> dict:

        if action_session is not None:
            action_session.retain()

        def invoke():
            try:
                with cancellation_scope(cancellation_token):
                    if cancellation_token:
                        cancellation_token.raise_if_cancelled()
                    result = handler(**arguments)
                    if cancellation_token:
                        cancellation_token.raise_if_cancelled()
                    return result
            finally:
                if action_session is not None:
                    action_session.release_reference()

        try:
            future = self._handler_executor.submit(invoke)
        except Exception:
            if action_session is not None:
                action_session.release_reference()
            return self._error(tool_name, "Tool executor is closed.")

        try:
            result = future.result(timeout=timeout)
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

            if cancellation_token:
                cancellation_token.cancel()
            future.cancel()

            return self._error(
                tool_name,
                f"Execution timed out after {timeout} seconds."
            )

        except KeyboardInterrupt:

            if cancellation_token:
                cancellation_token.cancel()
            future.cancel()
            raise

        except ActionCancelled as error:

            return self._error(tool_name, str(error))

        except Exception as e:

            return self._error(
                tool_name,
                str(e)
            )

    def close(self):
        if not self._closed:
            self._closed = True
            self._handler_executor.shutdown(wait=True, cancel_futures=True)

    # ======================================================
    # 5. ERROR RESPONSE
    # ======================================================

    def _error(self,tool_name: str,message: str) -> dict:

        return {
            "success": False,
            "tool": tool_name,
            "message": message
        }