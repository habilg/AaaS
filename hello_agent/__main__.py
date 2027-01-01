import sys

import anthropic

from hello_agent.agent import run_agent


def main() -> int:
    task = " ".join(sys.argv[1:])
    if not task:
        print('Usage: python -m hello_agent "your task"')
        return 2

    result = run_agent(anthropic.Anthropic(), task)
    if result.stop_reason != "end_turn":
        print(f"The agent did not finish: {result.stop_reason}")
    if result.answer:
        print(result.answer)
    print(
        f"\n{result.steps} steps, {result.input_tokens} input + "
        f"{result.output_tokens} output tokens, about ${result.cost:.6f}"
    )
    return 0 if result.stop_reason == "end_turn" else 1


if __name__ == "__main__":
    sys.exit(main())
