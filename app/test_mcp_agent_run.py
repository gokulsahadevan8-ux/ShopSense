import json
from types import SimpleNamespace

import app.order_agent as oa


def make_message(content=None, tool_calls=None):
    serialized_calls = None
    if tool_calls:
        serialized_calls = [
            {
                "id": call.id,
                "type": "function",
                "function": {
                    "name": call.function.name,
                    "arguments": call.function.arguments,
                },
            }
            for call in tool_calls
        ]

    return SimpleNamespace(
        content=content,
        tool_calls=tool_calls,
        model_dump=lambda exclude_none=True: {
            k: v
            for k, v in {
                "role": "assistant",
                "content": content,
                "tool_calls": serialized_calls,
            }.items()
            if v is not None
        },
    )


call_count = 0


def fake_completion(**kwargs):
    global call_count
    call_count += 1

    if call_count == 1:
        tool_call = SimpleNamespace(
            id="test-call-1",
            type="function",
            function=SimpleNamespace(
                name="lookup_order",
                arguments=json.dumps({"order_ref": "KW-O-000000"}),
            ),
        )
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=make_message(tool_calls=[tool_call])
                )
            ]
        )

    assert any(
        message.get("role") == "tool"
        for message in kwargs["messages"]
    ), "The MCP tool result was not added to the agent messages."

    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=make_message(
                    content="Order lookup completed using MCP."
                )
            )
        ]
    )


oa.completion = fake_completion

result = oa.run_agent(
    customer_message="Please look up order KW-O-000000.",
    order_details={"order": {"order_ref": "KW-O-000000"}},
    return_details=True,
)

print("AGENT RESULT:", result)
assert call_count == 2, f"Expected 2 model turns, got {call_count}"
print("PASS: agent run called the MCP-backed tool and continued with its result.")
