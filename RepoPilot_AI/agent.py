
"""CrewAI RepositoryAnalystAgent with Gemini retries and model fallbacks."""

import os
import random
import time

from crewai import Agent, Crew, LLM, Process, Task
from tools import RepositoryInfoTool, LanguageAnalyzerTool, READMEReaderTool


# Gemini model IDs
GEMINI_MODELS = [
    "gemini/gemini-3.8-flash",
    "gemini/gemini-3.5-flash-lite",
]


def _is_retryable(exc: Exception) -> bool:
    message = str(exc).lower()

    return any(
        term in message
        for term in (
            "503",
            "429",
            "resource_exhausted",
            "unavailable",
            "service unavailable",
            "rate limit",
            "too many requests",
        )
    )


def _make_llm(api_key: str, model: str):
    os.environ["GOOGLE_API_KEY"] = api_key

    return LLM(
        model=model,
        temperature=0.2,
        max_tokens=1500,
        timeout=30,
    )


def _crew(
    api_key: str,
    model: str,
    repository_url: str,
    question: str,
    activity: list[str],
):
    tools = [
        RepositoryInfoTool(),
        LanguageAnalyzerTool(),
        READMEReaderTool(),
    ]

    agent = Agent(
        role="Repository Analyst",
        goal=(
            "Give accurate, practical technical analysis "
            "grounded in live GitHub repository data."
        ),
        backstory=(
            "You are RepositoryAnalystAgent, a careful senior software engineer. "
            "You inspect repository metadata, language composition and README "
            "documentation. Never invent files, architecture, dependencies, "
            "or behavior not supported by evidence."
        ),
        llm=_make_llm(api_key, model),
        tools=tools,
        verbose=False,
        allow_delegation=False,
        max_iter=3,
    )

    task = Task(
        description=(
            f"Analyze this public GitHub repository: {repository_url}\n"
            f"User request: {question}\n\n"
            "Use the Repository Info Tool, Language Analyzer Tool, "
            "and README Reader Tool where relevant. "
            "For an initial repository analysis, use all three tools. "
            "For follow-up questions, use available tools when fresh "
            "evidence is needed. Explain findings clearly, distinguish "
            "facts from reasonable inferences, and mention when README "
            "evidence is insufficient. Use concise headings and practical "
            "technical detail."
        ),
        expected_output=(
            "A clear technical answer grounded in repository tool results."
        ),
        agent=agent,
    )

    crew = Crew(
        agents=[agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )

    activity.append(f"Starting RepositoryAnalystAgent with {model}")

    return crew.kickoff()


def ask_repository_agent(
    api_key: str,
    repository_url: str,
    question: str,
    activity: list[str],
    models: list[str] | None = None,
) -> str:

    """Retry temporary Gemini errors and use fallback models."""

    candidates = models or GEMINI_MODELS
    last_error = None

    for model in candidates[:2]:

        for attempt in range(2):

            try:
                result = _crew(
                    api_key,
                    model,
                    repository_url,
                    question,
                    activity,
                )

                activity.append(
                    f"Agent completed successfully using {model}"
                )

                return str(result)

            except Exception as exc:

                last_error = exc

                if not _is_retryable(exc):
                    activity.append(
                        f"Agent error on {model}: {type(exc).__name__}"
                    )
                    break

                if attempt < 1:

                    delay = min(
                        2 ** attempt + random.random(),
                        8,
                    )

                    activity.append(
                        f"Gemini temporary error on {model}; "
                        f"retry {attempt + 1}/2 in {delay:.1f}s"
                    )

                    time.sleep(delay)

                else:
                    activity.append(
                        f"Retries exhausted for {model}; "
                        "switching model if available"
                    )

    message = (
        str(last_error)[:500]
        if last_error
        else "Unknown Gemini error."
    )

    raise RuntimeError(
        "Gemini could not complete the request after retries "
        "and model fallbacks. Check your API key, model availability, "
        "quota, and billing settings. "
        f"Technical detail: {message}"
    )
