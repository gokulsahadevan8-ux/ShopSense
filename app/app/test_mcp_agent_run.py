import json
from types import SimpleNamespace

import app.order_agent as oa


def fake_message(content=None, tool_calls=None):
    data = {"role": "assistant", "content": content, "tool_calls": tool_calls}
    return SimpleNamespace(
        content=content,
        tool_calls=tool_calls,
        model_dump=lambda exclude_none=True: {
            k: v for k, v in data.items() if v is not None
        },
    )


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
            choices=[SimpleNamespace(message=fake_message(tool_calls=[tool_call])]
        )

    # Confirm the agent received the tool result before returning.
    assert any(m.get("role") == "tool" for m in kwargs["messages"])
    return SimpleNamespace(
        choices=[SimpleNamespace(
            message=fake_message(content="Order lookup completed using MCP.")
        )]
    )


call_count = 0
oa.completion = fake_completion

result = oa.run_agent(
    customer_message="Please look up order KW-O-000000.",
    order_details={"order": {"order_ref": "KW-O-000000"}},
    return_details=True,
)

print("AGENT RESULT:", result)
assert call_count == 2, f"Expected 2 model turns, got {call_count}"
print("PASS: agent run called the MCP-backed tool and continued with its result.")