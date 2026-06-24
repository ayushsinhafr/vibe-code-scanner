from pydantic import BaseModel, Field


class ScanRequest(BaseModel):
    code: str
    language: str = "auto"


class GitHubScanRequest(BaseModel):
    url: str = Field(..., description="GitHub file or repo URL")
    language: str = "auto"
    max_files: int = 50
    max_bytes: int = 500_000


class ApiKeyCreateRequest(BaseModel):
    name: str
