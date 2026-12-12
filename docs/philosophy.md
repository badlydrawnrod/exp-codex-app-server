# The Repository Operating System

**The purpose of the Repository Operating System (Repo OS) is to capture,
communicate, realise and preserve engineering intent.**

A repository should tell people and agents what we want to achieve and why.
It should help them work towards that outcome, check whether they achieved
it and make informed decisions about what to change next.

Knowledge, conventions, composable capabilities and enforcement mechanisms
are valuable insofar as they serve that purpose. As our understanding
develops, we should be able to challenge and revise our intent while keeping
the reasoning behind earlier decisions available.

## Make the shape of the repository communicate intent

**Someone who understands one component should be able to predict how to
find, use and combine the next one of its kind.** Consistent names, locations
and interfaces give a repository a grammar. People and language models can
learn it once and apply it to unfamiliar work.

For example, once you've found `hacks/skills/grug-review/SKILL.md`, you can
predict where to find the instructions for `skeptic-review`. The
[skill discovery code](../hacks/skill_discovery.py) uses the same convention
to check that Codex found the intended copy. One simple rule helps a person
navigate, an agent add a skill and a program detect a mistake.

The same idea applies where components connect. If two tools accept the same
kind of input, callers should recognise how to supply it. If their results
mean different things, that difference should be visible before someone
connects them. Familiar shapes are useful when people can trust what they
imply.

Embody these expectations in the environment wherever practical. A formatter
can settle routine choices, a type can prevent a mistaken connection and a
structural check can keep an entry point discoverable. Each removes something
a contributor would otherwise have to remember or rediscover.

## What intent adds to an instruction

Imagine arriving here with a small change to make and no access to earlier
conversations. You can find the code. Can you also find out which behaviour
someone relies on, why a boundary exists, who can change it and how to check
your work? What would you still need to ask an experienced contributor?

Coding agents make these gaps particularly visible because they often start
with little shared history. Closing the gaps helps everyone who comes after
us, including the person returning to their own work months later.

Consider a review command that writes JSON to standard output and sends
progress messages to standard error. The intent is that another tool can
read the result without having to separate findings from diagnostics.
Someone designing a web interface can carry that intent forward by keeping
live progress separate from the completed review, even though the interface
uses neither output stream.

Sometimes we discover what matters only by trying an idea. When an
experiment reveals an unexpected need, record what we learned and make
clear which decisions are still open.

## Where the analogy helps

An operating system gives independently written programs a few common
conventions that let them work together. Think of two programs exchanging
data through a file. The first can finish before anyone decides what the
second should do. A person can inspect the file, keep it, compare it with
another or try a different program.

We want that freedom in engineering work. Here, our first example is a
[review](architecture.md#composable-review-tools). Someone might read the
findings today, challenge one tomorrow and use it to explain a regression
months later. Each activity should be understandable without reconstructing
the original conversation.

The analogy ends where it starts prescribing machinery. Ordinary files, Git,
tests and a few well-chosen conventions may be sufficient. The name implies
no central service, universal schema, orchestration framework or prescribed
repository layout. This philosophy gives us questions to investigate.
Implementation authority comes from the work requested, and lasting
commitments belong in [explicit decisions](engineering.md#specifications).

## What makes a capability useful on its own?

The Unix philosophy encourages focused tools that work together. John
Ousterhout's idea of deep modules asks how much complexity a simple interface
hides. Both matter. If every caller has to discover skills, construct a prompt,
manage a Codex turn and validate its response, the caller still needs to know
how a review works. Running a review can be one useful operation even when
there is a great deal going on inside it.

Try the result with a second consumer. A Markdown report might need only the
findings and their attribution. Someone deciding whether to change a line of
code may also need to know which revision was examined and whether the
observation still holds. Independence from the reviewer leaves room for
evidence about the review. Let concrete uses reveal which information needs
to travel with the result.

Niklaus Wirth's emphasis on simplicity and the Grug Brained Developer's
suspicion of needless complexity give us a useful test. After we introduce
a new concept, what can a contributor now afford to forget?

## How the repository learns

Suppose someone sees an empty list of findings and concludes that every
reviewer finished successfully. Our [JSON experiments](specs/SPEC.md#review-output)
illustrate why this matters. One reviewer can finish with no findings while
another fails. A tool that collects only findings can lose that distinction.

A sentence in a guide can explain the risk. A reviewer might spot it in a new
consumer. Once we agree what that consumer should do, a test with a partial
result could catch a regression. An interface that makes callers handle
incomplete results explicitly could prevent the mistake in the first place.

Choose the strongest practical protection for the property we understand.
When the design can rule out a mistake simply, prefer that. Use deterministic
checks and tests for repeatable properties. Spend model effort where
interpretation and judgement help. Preserve the reasoning people will need
to challenge a constraint later, even when software enforces it.

These are alternatives we can combine or skip. If a simpler design removes a
recurring problem, we may be able to retire a review step, a check or a page
of instructions. That is a useful outcome.

## Keep people in control

A well-formed finding can be wrong. Several agents can share the same mistaken
assumption. A small reproduction may settle a question that another round of
reviews would leave open.

Keep the observation, supporting evidence, recommendation and decision
distinguishable. A human should be able to ask what happened, examine the
evidence, reject a recommendation and understand what was authorised. A
finding alone grants no permission to edit code or change a requirement.

Some coordination is worth keeping. Choosing between competing objectives
or deciding that an architectural constraint has outlived its purpose calls
for accountable judgement. Automation can gather the relevant information
and make the consequences easier to see.

## Questions to guide our thinking

Following Dave Farley's approach to engineering as learning, choose a small
experiment that could change our minds. These questions are prompts. Use
whichever ones help with the decision at hand.

- What outcome do we intend, and what evidence would show we achieved it?
- What are we uncertain about? What is the smallest useful way to find out?
- What would someone starting with only the repository have to guess?
- Can an existing capability do the work, alone or in combination?
- Which details could the caller safely forget? Which evidence would they lose?
- Could a simple deterministic check settle the question?
- Where do we need human judgement or authority?
- What result would persuade us to abandon the idea?
- If this works, what could we remove?

The philosophy itself is open to challenge. One test is to give a fresh
contributor a real question and see whether they can find the relevant
decisions, challenge an assumption and explain how they would check their
answer. If they still need the original conversation, we have learned where
to look next.
