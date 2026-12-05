import json


class ToolResultHandler:

    # ======================================
    # FORMAT TOOL RESULT
    # ======================================

    @staticmethod
    def format_result(tool_name, result):

        return {

            "role": "tool",

            "content": json.dumps(
                {
                    "tool": tool_name,
                    "result": result
                },
                ensure_ascii=False
            )

        }

    # ======================================
    # PROCESS MULTIPLE RESULTS
    # ======================================

    @staticmethod
    def process_results(results):

        formatted_results = []

        for tool_name, result in results:

            formatted_results.append(
                ToolResultHandler.format_result(
                    tool_name,
                    result
                )
            )

        return formatted_results

    # ======================================
    # HUMAN READABLE RESULT
    # ======================================

    @staticmethod
    def readable_result(result):

        if result.get("success"):

            return str(result.get("data"))

        return (
            "Tool execution failed: "
            + str(result.get("error", "Unknown error"))
        )