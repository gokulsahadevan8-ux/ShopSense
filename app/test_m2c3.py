import json
from types import SimpleNamespace

import app.order_agent as oa


# Force the model to call lookup_order once, then inspect
# the messages it receives after the tool returns an error.
tool_call = SimpleNamespace(
    id="test-call-1",
    function=SimpleNamespace(
        name="lookup_order",
        arguments=json.dumps({"order_ref": "KW-O-999999"}),
    ),
)

assistant_tool_message = SimpleNamespace(
    tool_calls=[tool_call],
    content=None,
    model_dump=lambda exclude_none=True: {
        "role": "assistant",
        "tool_calls": [
            {
                "id": "test-call-1",
                "type": "function",
                "function": {
                    "name": "lookup_order",
                    "arguments": json.dumps({"order_ref": "KW-O-999999"}),
                },
            }
        ],
    },
)

assistant_final_message = SimpleNamespace(
    tool_calls=None,
    content="I couldn't find that order.",
    model_dump=lambda exclude_none=True: {
        "role": "assistant",
        "content": "I couldn't find that order.",
    },
)

calls = 0


def fake_completion(**kwargs):
    global calls
    calls += 1

    if calls == 1:
        return SimpleNamespace(
            choices=[SimpleNamespace(message=assistant_tool_message)]
        )

    # This is the key assertion: the error must be in the next model call.
    tool_messages = [
        message for message in kwargs["messages"]
        if message.get("role") == "tool"
    ]

    print("\nTOOL MESSAGES RECEIVED BY MODEL:")
    print(json.dumps(tool_messages, indent=2))

    assert tool_messages, "FAIL: no tool result was passed back to the model"
    result = json.loads(tool_messages[-1]["content"])
    assert result.get("success") is False, f"Expected structured error, got: {result}"
    assert result.get("error"), f"Error message is missing: {result}"

    print("\nPASS: structured tool error reached the model.")
    return SimpleNamespace(
        choices=[SimpleNamespace(message=assistant_final_message)]
    )


oa.completion = fake_completion

result = oa.run_agent(
    customer_message="Please check the status of my order.",
    order_details={"order": {"order_ref": "KW-O-999999"}},
)

print("\nAGENT RESPONSE:")
print(result)