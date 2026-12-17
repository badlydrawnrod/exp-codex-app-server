"""Provider-independent values shared by review operations and adapters."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ReviewModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceLocation(ReviewModel):
    path: str
    side: Literal["base", "head"]
    start_line: int | None
    end_line: int | None


Severity = Literal["info", "low", "medium", "high"]


class Finding(ReviewModel):
    title: str
    severity: Severity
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


ScopeKind = Literal[
    "repository",
    "paths",
    "changes",
    "branch",
    "branch_changes",
    "comparison",
    "pull_request",
]
InputKind = Literal["repository", "paths", "diff"]
Strategy = Literal["independent", "sequential", "joint"]


class ScopeRequest(ReviewModel):
    """User-selected scope before refs and provider details are resolved."""

    kind: ScopeKind = "repository"
    paths: tuple[str, ...] = ()
    base_ref: str | None = None
    head_ref: str | None = None
    pull_request: int | None = Field(default=None, gt=0)


class ReviewerRequest(ReviewModel):
    """One reviewer in request order; runner is explicit only when qualified."""

    reviewer: str = Field(min_length=1)
    runner: str | None = Field(default=None, min_length=1)


class StrategyRequest(ReviewModel):
    runner: str = Field(min_length=1)
    strategy: Strategy


class RunnerOption(ReviewModel):
    runner: str | None = None
    name: str = Field(min_length=1)
    value: str


class ReviewRequest(ReviewModel):
    """Typed caller intent, independent of any runner's request shape."""

    target: str = Field(min_length=1)
    scope: ScopeRequest = ScopeRequest()
    reviewers: tuple[ReviewerRequest, ...] = Field(min_length=1)
    runner: str | None = None
    strategies: tuple[StrategyRequest, ...] = ()
    options: tuple[RunnerOption, ...] = ()


class ReviewerDefinition(ReviewModel):
    """Capabilities declared by one review definition."""

    id: str = Field(min_length=1)
    scope_kinds: frozenset[ScopeKind]
    input_kinds: frozenset[InputKind]
    compatible_runners: frozenset[str] = Field(min_length=1)
    required_runner: str | None = None

    @model_validator(mode="after")
    def validate_required_runner(self) -> Self:
        if (
            self.required_runner is not None
            and self.required_runner not in self.compatible_runners
        ):
            raise ValueError("Required runner must be compatible with the reviewer")
        return self


class RunnerDefinition(ReviewModel):
    """Capabilities declared by an execution adapter."""

    id: str = Field(min_length=1)
    reviewers: frozenset[str]
    scope_kinds: frozenset[ScopeKind]
    input_kinds: frozenset[InputKind]
    strategies: frozenset[Strategy] = Field(min_length=1)
    default_strategy: Strategy | None = None
    supports_shared_context: bool = False

    @model_validator(mode="after")
    def validate_default_strategy(self) -> Self:
        if (
            self.default_strategy is not None
            and self.default_strategy not in self.strategies
        ):
            raise ValueError("Default strategy must be supported by the runner")
        return self


class ResolvedSource(ReviewModel):
    """A source selected for scope or context, with only known identity facts."""

    side: Literal["base", "head"]
    kind: Literal["working_tree", "git_revision", "pull_request"]
    reference: str | None = None
    revision: str | None = None
    provider: str | None = None
    identity: str | None = None


class ResolvedScope(ReviewModel):
    request: ScopeRequest
    base: ResolvedSource | None = None
    head: ResolvedSource | None = None
    diff: str | None = None


review_schema = ReviewResult.model_json_schema()
