from enum import Enum
from dataclasses import dataclass


# ==========================================================
# PERMISSION LEVELS
# ==========================================================

class PermissionLevel(str, Enum):

    AUTOMATIC = "automatic"
    CONFIRMATION = "confirmation"
    RESTRICTED = "restricted"


# ==========================================================
# PERMISSION RESULT
# ==========================================================

@dataclass
class PermissionResult:

    allowed: bool
    requires_confirmation: bool = False
    message: str = ""


# ==========================================================
# PERMISSION MANAGER
# ==========================================================

class PermissionManager:

    def __init__(self):

        self._restricted_tools = set()

    # ======================================================
    # CHECK PERMISSION
    # ======================================================

    def check_permission(
        self,
        permission: str | PermissionLevel,
        user_confirmed: bool = False,
        restricted_approved: bool = False
    ) -> PermissionResult:

        # Validate permission level
        try:
            permission = PermissionLevel(permission)

        except ValueError:
            return PermissionResult(
                allowed=False,
                message="Invalid permission level."
            )

        # --------------------------------------------------
        # AUTOMATIC
        # --------------------------------------------------

        if permission == PermissionLevel.AUTOMATIC:

            return PermissionResult(
                allowed=True,
                message="Automatic permission granted."
            )

        # --------------------------------------------------
        # CONFIRMATION
        # --------------------------------------------------

        if permission == PermissionLevel.CONFIRMATION:

            if not user_confirmed:

                return PermissionResult(
                    allowed=False,
                    requires_confirmation=True,
                    message="User confirmation required."
                )

            return PermissionResult(
                allowed=True,
                message="User confirmation received."
            )

        # --------------------------------------------------
        # RESTRICTED
        # --------------------------------------------------

        if permission == PermissionLevel.RESTRICTED:

            if not restricted_approved:

                return PermissionResult(
                    allowed=False,
                    message="Restricted operation is not authorized."
                )

            if not user_confirmed:

                return PermissionResult(
                    allowed=False,
                    requires_confirmation=True,
                    message="Explicit user confirmation required."
                )

            return PermissionResult(
                allowed=True,
                message="Restricted operation authorized."
            )

        return PermissionResult(
            allowed=False,
            message="Permission denied."
        )