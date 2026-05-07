from __future__ import annotations

from story_engine import run_engine

"""
Before submitting the assignment, describe here in a few sentences what you would have built next if you spent 2 more hours on this project:

"""


def main():
    user_input = input("What kind of story do you want to hear? ")
    result = run_engine(user_input)
    print(result.story)
    print("\n---\n")
    print(
        "meta: "
        f"category={result.category} "
        f"attempts={result.attempts_used} "
        f"passed={result.passed} "
        f"score={result.final_scores.overall}/10 "
        f"prompt_version={result.prompt_version}"
    )


if __name__ == "__main__":
    main()
