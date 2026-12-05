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

    def check_permission(self, tool_definition):

        permission = tool_definition.permission

        if permission not in self.VALID_LEVELS:

            return False

        if permission == "blocked":

            return False

        if permission == "automatic":

            return True

        if permission == "confirmation":

            return self.request_confirmation(
                tool_definition
            )

        return False

    # ======================================
    # REQUEST USER CONFIRMATION
    # ======================================

    def request_confirmation(self, tool_definition):

        if self.confirmation_callback is None:

            return False

        try:

            return bool(
                self.confirmation_callback(
                    tool_definition
                )
            )

        except Exception:

            return False