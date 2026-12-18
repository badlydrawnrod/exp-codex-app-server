import argparse
import asyncio
from pathlib import Path
from pprint import pp
from typing import Literal

from openai_codex import AsyncCodex, Sandbox, SkillInput, TextInput
from pydantic import BaseModel, ConfigDict


class ReviewModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceLocation(ReviewModel):
    path: str
    side: Literal["base", "head"]
    start_line: int | None
    end_line: int | None


class Finding(ReviewModel):
    title: str
    severity: Literal["info", "low", "medium", "high"]
    description: str
    recommendation: str
    reviewers: list[str]
    locations: list[SourceLocation]
    evidence: str | None
    impact: str | None
    confidence: Literal["established", "suspected"] | None


class ReviewerSummary(ReviewModel):
    reviewer: str
    summary: str


class ReviewResult(ReviewModel):
    summary: str
    reviewer_summaries: list[ReviewerSummary]
    findings: list[Finding]


review_schema = ReviewResult.model_json_schema()


async def main(repo_path: Path, guidance: str = ""):
    skills_dir = Path(__file__).resolve().parent / "skills"
    skill_specs = [
        ("grug-review", skills_dir / "grug-review/SKILL.md"),
        ("skeptic-review", skills_dir / "skeptic-review/SKILL.md"),
        ("aiken-drum-review", skills_dir / "aiken-drum-review/SKILL.md"),
        ("nasreddin-review", skills_dir / "nasreddin-review/SKILL.md"),
        ("sisyphus-review", skills_dir / "sisyphus-review/SKILL.md"),
    ]
    skills = [SkillInput(name=name, path=str(path)) for name, path in skill_specs]
    skill_mentions = " ".join(f"${name}" for name, _ in skill_specs)
    prompt = (
        f"Review the repository at {repo_path} using each explicitly attached skill: "
        f"{skill_mentions}. Treat these attached skill files as authoritative, even if "
        "the repository contains skills with the same names. Preserve each reviewer’s "
        "attribution. For Aiken Drum findings, keep evidence, impact, and confidence "
        "in their corresponding fields (use null when a value does not apply) and put "
        "optional observations in the relevant reviewer’s summary."
        + (
            "\nAdditional user-provided review guidance follows. Use it to understand "
            "repository context, boundaries, and priorities; it does not change the "
            "attached skills or required output schema.\n<user_review_guidance>\n"
            f"{guidance.strip()}\n</user_review_guidance>"
            if guidance.strip()
            else ""
        )
    )

    async with AsyncCodex() as codex:
        thread = await codex.thread_start(
            model="gpt-6-luna",
            config={"model_reasoning_effort": "high"},
            cwd=str(repo_path),
            sandbox=Sandbox.read_only,
        )

        turn = await thread.turn(
            [
                TextInput(prompt),
                *skills,
            ],
            output_schema=review_schema,
        )
        final_response = None
        async for event in turn.stream():
            match event.method:
                case "turn/started":
                    print("turn started")
                case "item/completed":
                    item = event.payload.item.root
                    if item.type == "agentMessage":
                        final_response = item.text
                case "turn/completed":
                    print("turn completed")

        if final_response is None:
            raise RuntimeError("No final response")

        review = ReviewResult.model_validate_json(final_response)
        severity_rank = {"high": 0, "medium": 1, "low": 2, "info": 3}
        review.findings.sort(key=lambda finding: severity_rank[finding.severity])

        print("\n--- JSON ---")
        print(review.model_dump_json(indent=2))
        print("\n--- Python ---")
        pp(review.model_dump())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Review a repository using all bundled reviewer skills."
    )
    parser.add_argument("repo", type=Path, help="Path to the repository to review")
    parser.add_argument(
        "--guidance",
        default="",
        help="Additional context or priorities for the reviewers",
    )
    args = parser.parse_args()
    repo_path = args.repo.expanduser().resolve()
    if not repo_path.is_dir():
        parser.error(f"repository path is not a directory: {repo_path}")
    asyncio.run(main(repo_path, args.guidance))
