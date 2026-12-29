"""Three CrewAI tools backed by the public GitHub REST API."""
import json
from pydantic import BaseModel, Field
from crewai.tools import BaseTool
from github_client import GitHubClient, parse_repo_url


class RepositoryURLInput(BaseModel):
    repository_url: str = Field(..., description="Public GitHub repository URL")


class RepositoryInfoTool(BaseTool):
    name: str = "Repository Info Tool"
    description: str = "Fetch repository name, description, stars, forks, open issues and owner from GitHub."
    args_schema: type[BaseModel] = RepositoryURLInput

    def _run(self, repository_url: str) -> str:
        owner, repo = parse_repo_url(repository_url)
        return json.dumps(GitHubClient().repository_info(owner, repo), indent=2)


class LanguageAnalyzerTool(BaseTool):
    name: str = "Language Analyzer Tool"
    description: str = "Retrieve programming languages and their byte counts and percentage usage."
    args_schema: type[BaseModel] = RepositoryURLInput

    def _run(self, repository_url: str) -> str:
        owner, repo = parse_repo_url(repository_url)
        return json.dumps(GitHubClient().languages(owner, repo), indent=2)


class READMEReaderTool(BaseTool):
    name: str = "README Reader Tool"
    description: str = "Fetch and decode the public repository README documentation. Return its text for analysis."
    args_schema: type[BaseModel] = RepositoryURLInput

    def _run(self, repository_url: str) -> str:
        owner, repo = parse_repo_url(repository_url)
        return json.dumps(GitHubClient().readme(owner, repo), ensure_ascii=False)
