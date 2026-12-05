from dataclasses import dataclass
from typing import Any


@dataclass
class ToolDefinition:

    name: str
    description: str
    parameters: dict
    permission: str = "automatic"
    timeout: int = 15

    def to_ollama_format(self) -> dict:

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters
            }
        }


# ==========================================
# TOOL DEFINITIONS
# ==========================================

def get_default_tools():

    return [

        # ----------------------------------
        # 1. SYSTEM INFORMATION
        # ----------------------------------

        ToolDefinition(
            name="get_system_info",

            description=(
                "Get basic information about the computer, "
                "including operating system, CPU, memory and "
                "available disk space."
            ),

            parameters={
                "type": "object",
                "properties": {},
                "required": []
            },

            permission="automatic",
            timeout=10
        ),

        # ----------------------------------
        # 2. OPEN WEBSITE
        # ----------------------------------

        ToolDefinition(
            name="open_website",

            description=(
                "Open a URL in the default browser only when the user explicitly "
                "asks for a website, link, or browser page. Do not use this for "
                "a named desktop application, even if it has a website."
            ),

            parameters={
                "type": "object",

                "properties": {
                    "url": {
                        "type": "string",
                        "description": "Website URL"
                    }
                },

                "required": ["url"]
            },

            permission="automatic",
            timeout=10
        ),

        # ----------------------------------
        # 3. OPEN APPLICATION
        # ----------------------------------

        ToolDefinition(
            name="open_application",

            description=(
                "Launch an installed, allowlisted Windows application by name. "
                "Always use this when the user asks to open, run, or launch a "
                "named application, even if it also has a website. Pass the "
                "requested application name. Do not answer that no app tool is "
                "available without first trying this tool."
            ),

            parameters={
                "type": "object",

                "properties": {
                    "application": {
                        "type": "string",
                        "description": "Application name"
                    }
                },

                "required": ["application"]
            },

            permission="automatic",
            timeout=10
        ),

        # ----------------------------------
        # 4. GET CURRENT TIME
        # ----------------------------------

        ToolDefinition(
            name="get_current_time",

            description=(
                "Get the current local date and time."
            ),

            parameters={
                "type": "object",
                "properties": {},
                "required": []
            },

            permission="automatic",
            timeout=5
        )

    ]