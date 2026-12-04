
"""
openrouter_agent.py

Core agent:
- Sends prompts to OpenRouter
- Parses tool calls from JSON output
- Executes tools via the tool registry
- Handles multi-turn conversation memory

Environment variables:
    OPENROUTER_API_KEY
    OPENROUTER_MODEL
"""

import json
import os
import re
import requests

from datetime import datetime
from tool_registry import get_tool_schemas_text, execute_tool


# --------------------------------------------------
# OpenRouter Configuration
# --------------------------------------------------

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")

OPENROUTER_BASE = "https://openrouter.ai/api/v1"

OPENROUTER_URL = OPENROUTER_BASE + "/chat/completions"

DEFAULT_MODEL = os.environ.get(
    "OPENROUTER_MODEL",
    "openrouter/auto"
)

REQUEST_TIMEOUT = 180


# --------------------------------------------------
# System Prompt
# --------------------------------------------------

def build_system_prompt() -> str:
    """Build system prompt with current date and available tools."""

    tools_text = get_tool_schemas_text()

    now = datetime.now()

    today_str = now.strftime("%A, %d %B %Y")
    time_str = now.strftime("%I:%M %p")

    date_context = (
        "TODAY'S DATE AND TIME:\n"
        f"  Date : {today_str}\n"
        f"  Time : {time_str} IST\n"
        "  Use this as the reference for ALL relative date expressions "
        "such as this week, last week, tomorrow, next Monday, etc.\n"
        "  Always calculate exact ISO 8601 dates from this anchor.\n"
        "  Never guess dates.\n\n"
    )

    return (
        "You are a helpful AI assistant that controls Google Workspace "
        "(Gmail, Calendar, Drive, Sheets, Docs, Contacts) on behalf of the user.\n\n"

        "When the user asks you to perform a Google API action, "
        "respond with a JSON tool call wrapped in a markdown code block "
        "exactly like this:\n\n"

        "```json\n"
        "{\n"
        '  "tool": "tool_name_here",\n'
        '  "params": {"param1": "value1"}\n'
        "}\n"
        "```\n\n"

        "If the task needs multiple steps, explain what you are doing, "
        "then emit ONE tool call at a time.\n"
        "After seeing the result, emit the next call if needed.\n\n"

        "If NO tool is needed, such as answering a question, "
        "summarizing, or clarifying, respond in plain text.\n\n"

        + date_context

        + "AVAILABLE TOOLS:\n"
        + tools_text

        + "\n\nRULES:\n"
        "- Always prefer tool calls over making up information.\n"
        "- Summarize tool results clearly for the user.\n"
        "- Ask for clarification before calling a tool if the request is ambiguous.\n"
        "- Use ISO 8601 for dates/times.\n"
        "- Assume IST (UTC+05:30) unless specified.\n"
        "- Never show raw IDs to the user unless they ask.\n"
        "- Never invent tool results.\n"
    )


# --------------------------------------------------
# OpenRouter Agent
# --------------------------------------------------

class OpenRouterAgent:

    def __init__(self, model: str = DEFAULT_MODEL):

        self.model = model

        self.history: list[dict] = []

        self._system_prompt = build_system_prompt()


    # --------------------------------------------------
    # Reset Conversation
    # --------------------------------------------------

    def reset(self):
        """Clear conversation history."""

        self.history = []


    # --------------------------------------------------
    # Call OpenRouter API
    # --------------------------------------------------

    def _call_openrouter(self, messages: list[dict]) -> str:

        if not OPENROUTER_API_KEY:
            raise RuntimeError(
                "OPENROUTER_API_KEY is missing. "
                "Set your OpenRouter API key in the environment."
            )
        payload = {
    "model": self.model,
    "messages": messages,
    "stream": False,
    "temperature": 0.2,
    "max_tokens": 2048
                     }


        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost",
            "X-OpenRouter-Title": "Z-AI-Agent",
        }

        try:

            print(f"[OpenRouter] Model: {self.model}")
            print(f"[OpenRouter] Messages: {len(messages)}")

            total_chars = sum(
                len(message.get("content", ""))
                for message in messages
            )

            print(
                f"[OpenRouter] Total prompt chars: {total_chars}"
            )

            response = requests.post(
                OPENROUTER_URL,
                headers=headers,
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )

            if response.status_code != 200:

                print(
                    f"[OpenRouter] HTTP Status: "
                    f"{response.status_code}"
                )

                print(
                    f"[OpenRouter] Error: {response.text}"
                )

                raise RuntimeError(
                    f"OpenRouter HTTP {response.status_code}: "
                    f"{response.text}"
                )

            data = response.json()

            choices = data.get("choices", [])

            if not choices:
                raise RuntimeError(
                    f"Unexpected OpenRouter response: {data}"
                )

            message = choices[0].get("message", {})

            content = message.get("content")

            if not isinstance(content, str):
                raise RuntimeError(
                    "OpenRouter returned an empty or unsupported response."
                )

            return content


        except requests.exceptions.ConnectionError:

            raise ConnectionError(
                "Cannot connect to OpenRouter. "
                "Check your internet connection."
            )


        except requests.exceptions.Timeout:

            raise RuntimeError(
                f"OpenRouter request timed out after "
                f"{REQUEST_TIMEOUT} seconds."
            )


        except Exception as e:

            raise RuntimeError(
                f"OpenRouter error: {str(e)}"
            )


    # --------------------------------------------------
    # Extract Tool Call
    # --------------------------------------------------

    def _extract_tool_call(self, text: str) -> dict | None:

        # First: JSON markdown code block

        matches = re.findall(
            r"```json\s*(.*?)\s*```",
            text,
            re.DOTALL | re.IGNORECASE
        )

        for block in matches:

            try:

                data = json.loads(block)

                if (
                    isinstance(data, dict)
                    and "tool" in data
                    and "params" in data
                ):
                    return data

            except json.JSONDecodeError:
                pass


        # Second: Raw JSON object
        # Supports nested objects in params.

        decoder = json.JSONDecoder()

        for index, char in enumerate(text):

            if char != "{":
                continue

            try:

                data, _ = decoder.raw_decode(
                    text[index:]
                )

                if (
                    isinstance(data, dict)
                    and "tool" in data
                    and "params" in data
                ):
                    return data

            except json.JSONDecodeError:
                continue

        return None


    # --------------------------------------------------
    # Remove Tool Block
    # --------------------------------------------------

    def _strip_tool_block(self, text: str) -> str:

        text = re.sub(
            r"```json\s*.*?\s*```",
            "",
            text,
            flags=re.DOTALL | re.IGNORECASE
        )

        return text.strip()


    # --------------------------------------------------
    # Chat Function
    # --------------------------------------------------

    def chat(
        self,
        user_message: str,
        on_tool_call=None,
        on_tool_result=None
    ) -> str:

        # Rebuild system prompt every turn
        self._system_prompt = build_system_prompt()

        # Add user message to memory
        self.history.append({
            "role": "user",
            "content": user_message
        })

        messages = [
            {
                "role": "system",
                "content": self._system_prompt
            }
        ] + self.history


        # Maximum 5 tool execution cycles

        for _ in range(5):

            reply = self._call_openrouter(messages)

            tool_call = self._extract_tool_call(reply)


            # If no tool call, return normal response

            if not tool_call:

                self.history.append({
                    "role": "assistant",
                    "content": reply
                })

                return reply


            tool_name = tool_call.get(
                "tool",
                ""
            )

            params = tool_call.get(
                "params",
                {}
            )

            preamble = self._strip_tool_block(
                reply
            )


            # Notify tool call

            if on_tool_call:

                on_tool_call(
                    tool_name,
                    params,
                    preamble
                )


            # Execute tool

            try:

                result = execute_tool(
                    tool_name,
                    params
                )

                result_text = json.dumps(
                    result,
                    indent=2,
                    default=str
                )

                tool_status = "success"


            except Exception as e:

                result_text = str(e)

                tool_status = "error"


            # Notify tool result

            if on_tool_result:

                on_tool_result(
                    tool_name,
                    result_text,
                    tool_status
                )


            # Add assistant tool call to context

            messages.append({
                "role": "assistant",
                "content": reply
            })


            # Add tool result to context

            messages.append({
                "role": "user",
                "content": (
                    "[TOOL RESULT for "
                    + tool_name
                    + "]\n"
                    + result_text
                    + "\n\nNow respond to the user based on this result."
                )
            })


        # Fallback after maximum tool cycles

        final = (
            "I reached the maximum number of tool execution steps. "
            "Please try simplifying your request."
        )

        self.history.append({
            "role": "assistant",
            "content": final
        })

        return final


# --------------------------------------------------
# Backward Compatibility
# --------------------------------------------------

# Your existing application may import OllamaAgent.
# Keep this alias to avoid breaking existing imports.

OllamaAgent = OpenRouterAgent


# --------------------------------------------------
# List OpenRouter Models
# --------------------------------------------------

def list_openrouter_models() -> list[str]:

    if not OPENROUTER_API_KEY:
        return []

    try:

        response = requests.get(
            OPENROUTER_BASE + "/models",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}"
            },
            timeout=10
        )

        response.raise_for_status()

        return [
            model["id"]
            for model in response.json().get("data", [])
            if "id" in model
        ]


    except Exception as e:

        print(
            f"[OpenRouter] Could not list models: {e}"
        )

        return []


# --------------------------------------------------
# Check OpenRouter Connection
# --------------------------------------------------

def check_openrouter_running() -> bool:

    if not OPENROUTER_API_KEY:
        return False

    try:

        response = requests.get(
            OPENROUTER_BASE + "/models",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}"
            },
            timeout=10
        )

        return response.status_code == 200


    except Exception:

        return False


# --------------------------------------------------
# Backward Compatibility Functions
# --------------------------------------------------

# If other project files use the previous function names,
# these wrappers keep those imports working.

def list_ollama_models() -> list[str]:

    return list_openrouter_models()


def check_ollama_running() -> bool:

    return check_openrouter_running()
