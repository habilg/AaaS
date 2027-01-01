"""The agent loop, written by hand so every step is visible."""

from dataclasses import dataclass

from hello_agent.tools import TOOL_DEFINITIONS, run_tool

MODEL = "claude-haiku-5-5"
# USD per token, for prompts up to 100K tokens (checked 2027-01-01):
# https://platform.claude.com/docs/en/about-claude/pricing
INPUT_PRICE = 0.10 / 1_000_000
OUTPUT_PRICE = 0.50 / 1_000_000

SYSTEM_PROMPT = (
    "You are a helpful assistant. Use your tools for arithmetic and for the "
    "current time instead of guessing. Answer in the user's language."
)


@dataclass
class AgentResult:
    answer: str
    stop_reason: str  # "end_turn" means the agent finished normally
    steps: int
    input_tokens: int
    output_tokens: int

    @property
    def cost(self) -> float:
        return self.input_tokens * INPUT_PRICE + self.output_tokens * OUTPUT_PRICE


def run_agent(client, task: str, max_steps: int = 6, log=print) -> AgentResult:
    """Run until the model finishes or max_steps model calls have been made."""
    if max_steps < 1:
        raise ValueError("max_steps must be at least 1")

    messages = [{"role": "user", "content": task}]
    input_tokens = output_tokens = 0

    for step in range(1, max_steps + 1):
        # 1. THINK: the API has no memory, so send the whole conversation again.
        response = client.messages.create(
            model=MODEL,
            max_tokens=4000,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            output_config={"effort": "low"},
            messages=messages,
        )
        input_tokens += response.usage.input_tokens
        output_tokens += response.usage.output_tokens
        answer = "".join(block.text for block in response.content if block.type == "text")

        # 2. DONE? Anything except "tool_use" ends the loop.
        if response.stop_reason != "tool_use":
            return AgentResult(answer, response.stop_reason, step, input_tokens, output_tokens)

        # 3. ACT: run every tool the model asked for.
        results = []
        for block in response.content:
            if block.type == "tool_use":
                output, failed = run_tool(block.name, block.input)
                log(f"[step {step}] {block.name}({block.input}) -> {output}")
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": output,
                        "is_error": failed,
                    }
                )

        # 4. OBSERVE: add the request and its results, then go around again.
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": results})

    return AgentResult("", "max_steps", max_steps, input_tokens, output_tokens)
