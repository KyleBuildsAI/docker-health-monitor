"""
Setup script for Docker Health Monitor package.
"""

import os
import re
from pathlib import Path
from setuptools import setup, find_packages

# Get the directory containing this file
here = Path(__file__).parent.absolute()

# Read the README file for long description
readme_file = here / "README.md"
if readme_file.exists():
    with open(readme_file, "r", encoding="utf-8") as f:
        long_description = f.read()
else:
    long_description = "CLI tool that checks Docker container health and generates summary reports"

# Read requirements from requirements.txt
requirements_file = here / "requirements.txt"
if requirements_file.exists():
    with open(requirements_file, "r", encoding="utf-8") as f:
        requirements = [
            line.strip() 
            for line in f.readlines() 
            if line.strip() and not line.startswith("#")
        ]
else:
    requirements = [
        "docker>=6.0.0",
        "click>=8.0.0", 
        "rich>=13.0.0",
        "pydantic>=1.10.0"
    ]

# Get version from package __init__.py
init_file = here / "docker_health_monitor" / "__init__.py"
version = "0.1.0"  # fallback version
if init_file.exists():
    with open(init_file, "r", encoding="utf-8") as f:
        content = f.read()
        version_match = re.search(r"__version__\s*=\s*[\"']([^\"']+)[\"']", content)
        if version_match:
            version = version_match.group(1)

setup(
    name="docker-health-monitor",
    version=version,
    author="Docker Health Monitor Team",
    author_email="contact@example.com",
    description="CLI tool that checks Docker container health and generates summary reports",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/example/docker-health-monitor",
    project_urls={
        "Bug Tracker": "https://github.com/example/docker-health-monitor/issues",
        "Documentation": "https://github.com/example/docker-health-monitor#readme",
        "Source Code": "https://github.com/example/docker-health-monitor",
    },
    packages=find_packages(exclude=["tests", "tests.*"]),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Intended Audience :: System Administrators",
        "Topic :: System :: Systems Administration",
        "Topic :: Utilities",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Operating System :: OS Independent",
        "Environment :: Console",
    ],
    keywords="docker container health monitoring cli devops",
    python_requires=">=3.8",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
            "black>=22.0.0",
            "flake8>=5.0.0",
            "mypy>=1.0.0",
            "pre-commit>=2.20.0",
        ],
        "test": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
            "pytest-mock>=3.10.0",
            "docker>=6.0.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "docker-health-monitor=main:main",
            "dhm=main:main",
        ],
    },
    include_package_data=True,
    package_data={
        "docker_health_monitor": [
            "templates/*.html",
            "templates/*.css",
            "config/*.yaml",
            "config/*.json",
        ],
    },
    zip_safe=False,
    platforms=["any"],
    license="MIT",
    license_files=["LICENSE"],
)