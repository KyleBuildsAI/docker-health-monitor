"""
Docker Health Monitor Package

A CLI tool for checking Docker container health and generating summary reports.
"""

__version__ = "0.1.0"
__author__ = "Docker Health Monitor Team"
__email__ = "contact@example.com"
__description__ = "CLI tool that checks Docker container health and generates summary reports"

# Package-level imports for convenience
from .config import Config
from .docker_client import DockerClient
from .health_checker import HealthChecker
from .reporter import Reporter, ReportFormat

__all__ = [
    "Config",
    "DockerClient", 
    "HealthChecker",
    "Reporter",
    "ReportFormat",
    "__version__",
]