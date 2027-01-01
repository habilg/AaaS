# Step 1: Agent basics

## Concepts

**Chatbot or agent.** A chatbot turns one message into one reply. An agent gets a
task and decides for itself which steps and tools it needs.

**Tool.** A function in our code that the model may ask for. The model never runs
it. It sends a name and arguments, our code runs the function, and the result goes
back to the model. The model knows a tool only by its description and input schema.

**Agent loop.** Each turn of the loop in `hello_agent/agent.py` does this:

1. Think: send the conversation to the model.
2. Check: if the model did not ask for a tool, stop.
3. Act: run each requested tool.
4. Observe: add the results to the conversation and repeat.

**Token.** A small piece of text, and the unit of billing. Input and output are
priced separately. The API has no memory, so each step sends the whole conversation
again. Later steps therefore cost more than earlier ones.

## Code map

| File | Role |
|---|---|
| `hello_agent/tools.py` | The tools and the descriptions the model reads |
| `hello_agent/agent.py` | The loop, the step limit and token counting |
| `hello_agent/__main__.py` | The command line |
| `tests/test_agent.py` | Tests with a scripted model, free to run |

## Pitfalls and what the code does about them

| Pitfall | Protection |
|---|---|
| The agent loops forever and spends money | At most 6 model calls per task (`max_steps`) |
| A tool fails | The error goes back to the model so it can try again |
| The model writes dangerous code as tool input | The calculator allows only numbers and `+ - * /`, and never calls `eval()` |
| A reply is cut off in the middle of a tool call | Tools run only when `stop_reason` is `tool_use` |

The step limit caps one task, not the total bill. Prepaid credit with auto-reload
turned off is the outer limit.

## Exercises

1. Set `max_steps=1` in `__main__.py` and ask for a calculation. What happens, and why?
2. Make the calculator's description vague. Does the model still choose it?
3. Add a third tool, such as one that counts the words in a text.
