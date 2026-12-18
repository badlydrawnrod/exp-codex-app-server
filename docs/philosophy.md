# The Repository Operating System

**The purpose of the Repository Operating System (Repo OS) is to capture,
communicate, realise and preserve engineering intent.**

Imagine arriving with a change to make and no access to earlier conversations.
Can you discover what people rely on, why a boundary exists, who can change it
and how to check your work? Agents often start here. So do people returning
to their own code months later.

## Make the shape of the repository communicate intent

**After learning one component, a contributor should be able to predict how
to find, use and combine the next one of its kind.** Consistent names, locations
and interfaces give the repository a grammar that people and language models
can learn once.

Find `hacks/skills/grug-review/SKILL.md` and you can predict where Skeptic
lives. The [discovery code](../hacks/skill_discovery.py) uses that same
convention to check that Codex found the intended copy. One rule helps a
person navigate, an agent add a skill and a program detect a mistake.

Familiar shapes carry a promise. Both [JSON commands](specs/SPEC.md#review-output)
write valid JSON on success, yet one returns a review and the other a session
that can include failures. Make differences like this visible where people
connect components. Otherwise regularity can mislead the caller.

## Preserve the reason behind a rule

A CLI writes JSON to stdout and progress to stderr so another program can
read the result without filtering diagnostics. Knowing why lets someone
carry the intent into a web app by separating live progress from the
completed review.

Embody agreed intent in the environment. A formatter can settle routine
choices. A type can prevent a mistaken connection. A regression test can
protect behaviour long after the original discussion. Keep the rationale
discoverable so future contributors can challenge the rule as needs change.

## Design tools for people, agents and programs

A person reading the repository and an agent working from a small part of
it should be able to find the same operation, understand its consequences
and check its outcome. Give each interface access to the same underlying
capabilities and rules. Keep the information useful outside the interface
that produced it.

For example, someone investigating one finding should be able to retrieve
its evidence and attribution without replaying a review or reading an entire
transcript. See [how to check a tool from the caller’s perspective](engineering.md#check-a-tool-from-the-callers-perspective).

## Make independent work possible

The operating system analogy is useful where simple conventions let
independent programs cooperate. A reviewer can finish before someone decides
to read its findings, challenge one or use it to explain a regression. Each
consumer needs enough evidence to interpret the result. Rendering a title
may need only the finding. Assessing a source excerpt may require the exact
revision examined.

The Unix philosophy encourages focused tools. John Ousterhout's deep modules
remind us to hide complexity from callers. If every consumer must understand
Codex turns to read a finding, we have passed the work on to the caller.
In the spirit of Niklaus Wirth and the Grug Brained Developer, ask what a
new abstraction lets the caller forget. Ordinary files and existing tools
may suffice. The analogy implies no framework, central service or fixed layout.

## Keep people in control

A well-formed finding can be wrong. Several agents can share one mistaken
assumption. A small reproduction might settle the question. Distinguish the
observation, evidence, recommendation and authorised decision so a person
can inspect and challenge each. A finding alone grants no permission to edit
code or change requirements.

We sometimes discover our intent through experimentation. Preserve what we
learn, identify what remains open and let people revise earlier decisions
without losing the reasoning behind them.

## Questions to guide our thinking

Following Dave Farley's approach to engineering as learning, choose a small
experiment that could change our minds. Use whichever questions help.

- What outcome do we want? What evidence would change our view?
- What would someone with only the repository have to guess?
- Which existing capabilities could we combine? What evidence might get lost?
- What could we check mechanically? What requires human judgement?
- If this works, what could we remove?

The philosophy itself is open to challenge. Try giving a fresh contributor
a real question. Notice when they need the original conversation.
That’s a clue to what the repository could explain or enforce.
