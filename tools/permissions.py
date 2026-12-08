import inspect
import logging


logger = logging.getLogger(__name__)


class PermissionManager:

    VALID_LEVELS = {
        "automatic",
        "confirmation",
        "blocked"
    }

    def __init__(self, confirmation_callback=None):

        self.confirmation_callback = confirmation_callback

    # ======================================
    # CHECK PERMISSION
    # ======================================

    def check_permission(self, tool_definition, arguments=None):

        permission = tool_definition.permission

        if permission not in self.VALID_LEVELS:

            return False

        if permission == "blocked":

            return False

        if permission == "automatic":

            return True

        if permission == "confirmation":

            return self.request_confirmation(
                tool_definition,
                arguments or {},
            )

        return False

    # ======================================
    # REQUEST USER CONFIRMATION
    # ======================================

    def request_confirmation(self, tool_definition, arguments=None):

        if self.confirmation_callback is None:

            return False

        try:
            callback_signature = inspect.signature(
                self.confirmation_callback
            )
        except (TypeError, ValueError):
            callback_arguments = (tool_definition, arguments or {})
        else:
            try:
                callback_signature.bind(tool_definition, arguments or {})
                callback_arguments = (tool_definition, arguments or {})
            except TypeError:
                try:
                    callback_signature.bind(tool_definition)
                except TypeError:
                    logger.error("Invalid permission confirmation callback signature")
                    return False
                callback_arguments = (tool_definition,)

        try:
            return bool(
                self.confirmation_callback(*callback_arguments)
            )

        except Exception:
            logger.exception("Permission confirmation callback failed")
            return False