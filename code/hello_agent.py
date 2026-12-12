"""A tiny local agent that asks Ollama to call a Python greeting function."""

import argparse
import os
import sys

from ollama import Client, ResponseError


def say_hello(name: str) -> str:
    """Return a hello-world greeting.

    Args:
        name: The person or thing to greet.
    """
    return f"Hello, {name}!"


def run_agent(name: str) -> None:
    client = Client(host=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"))
    model = os.getenv("OLLAMA_MODEL", "qwen3:4b")
    tools = {"say_hello": say_hello}
    messages = [
        {
            "role": "system",
            "content": (
                "You are a greeting agent. Call say_hello with the requested name. "
                "Once the tool returns, reply with its greeting and stop."
            ),
        },
        {"role": "user", "content": f"Please greet {name}."},
    ]

    for _ in range(5):
        response = client.chat(
            model=model,
            messages=messages,
            tools=list(tools.values()),
            think=False,
        )
        messages.append(response.message)

        if not response.message.tool_calls:
            print(response.message.content)
            return

        for call in response.message.tool_calls:
            function = tools.get(call.function.name)
            if function is None:
                raise ValueError(f"Unknown tool: {call.function.name}")
            result = function(**call.function.arguments)
            print(f"Tool result: {result}")
            messages.append({
                "role": "tool",
                "tool_name": call.function.name,
                "content": result,
            })

    raise RuntimeError("Agent reached the five-step limit without a final reply.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?", default="world", help="Name to greet")
    args = parser.parse_args()
    try:
        run_agent(args.name)
    except ConnectionError:
        sys.exit("Cannot reach Ollama. Check the container and OLLAMA_HOST.")
    except ResponseError as error:
        sys.exit(f"Ollama error: {error}")
