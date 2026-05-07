# Hippocratic AI Coding Assignment
Welcome to the [Hippocratic AI](https://www.hippocraticai.com) coding assignment

## Instructions
The attached code is a simple python script skeleton. Your goal is to take any simple bedtime story request and use prompting to tell a story appropriate for ages 5 to 10.
- Incorporate a LLM judge to improve the quality of the story
- Provide a block diagram of the system you create that illustrates the flow of the prompts and the interaction between judge, storyteller, user, and any other components you add
- Do not change the openAI model that is being used. 
- Please use your own openAI key, but do not include it in your final submission.
- Otherwise, you may change any code you like or add any files

---

## Rules
- This assignment is open-ended
- You may use any resources you like with the following restrictions
   - They must be resources that would be available to you if you worked here (so no other humans, no closed AIs, no unlicensed code, etc.)
   - Allowed resources include but not limited to Stack overflow, random blogs, chatGPT et al
   - You have to be able to explain how the code works, even if chatGPT wrote it
- DO NOT PUSH THE API KEY TO GITHUB. OpenAI will automatically delete it

---

## What does "tell a story" mean?
It should be appropriate for ages 5-10. Other than that it's up to you. Here are some ideas to help get the brain-juices flowing!
- Use story arcs to tell better stories
- Allow the user to provide feedback or request changes
- Categorize the request and use a tailored generation strategy for each category

---

## How will I be evaluated
Good question. We want to know the following:
- The efficacy of the system you design to create a good story
- Are you comfortable using and writing a python script
- What kinds of prompting strategies and agent design strategies do you use
- Are the stories your tool creates good?
- Can you understand and deconstruct a problem
- Can you operate in an open-ended environment
- Can you surprise us

---

## Other FAQs
- How long should I spend on this? 
No more than 2-3 hours
- Can I change what the input is? 
Sure
- How long should the story be?
You decide

---

## How To Run

1. Install dependencies (pinning matters because this code uses the legacy `openai.ChatCompletion` API):
   - `python3 -m venv .venv`
   - `source .venv/bin/activate`
   - `pip install -r requirements.txt`
2. Set your API key:
   - `export OPENAI_API_KEY="YOUR_KEY_HERE"`
3. Run the demo:
   - `python3 main.py`
4. Run tests:
   - `python3 -m unittest discover -s tests`

## System Design (Block Diagram)

```mermaid
flowchart TD
  U["User (free-text request)"] --> N["Input normalizer"]
  N --> C["Category classifier (LLM, JSON-only)"]
  C --> G1["Storyteller generator (LLM)"]
  G1 --> J["LLM judge (rubric, JSON-only)"]
  J --> D{"Pass thresholds?<br>(overall>=8, safety>=9,<br>age_fit/coziness/ending>=8)"}
  D -- Yes --> S["Final safety gate (LLM, strict)"]
  S --> O["Return story + metadata"]
  D -- No --> R["Reviser/regenerator (LLM)<br>(uses judge rewrite instructions)"]
  R --> G1
  D -- "3 attempts exhausted" --> B["Best-so-far selector"]
  B --> S
  S -- "fails safety" --> F["Guaranteed-safe fallback story"]
  F --> O
```

## Prompting Strategy (high level)

- Shared bedtime invariants live in `prompts/shared.md` (cozy tone, structure, pacing, and safety rules).
- Category prompts live in `prompts/categories/` (fantasy / animal / everyday) and steer style while inheriting shared rules.
- A judge prompt (`prompts/judge.md`) scores stories and provides actionable rewrite instructions.
- The engine loops generation → judge → revise up to 3 times, returning best-so-far when needed.
