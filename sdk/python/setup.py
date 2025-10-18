"""
Setup script for the Codex Python SDK.
"""

from setuptools import setup, find_packages

setup(
    name="codex-sdk",
    version="0.0.0-dev",
    description="Python SDK for Codex APIs",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    author="OpenAI",
    author_email="support@openai.com",
    url="https://github.com/openai/codex",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    package_data={
        "codex_sdk": ["vendor/**/*"],
    },
    python_requires=">=3.8",
    install_requires=[],
    extras_require={
        "dev": [
            "pytest>=7.0",
            "pytest-asyncio>=0.21.0",
            "black>=22.0",
            "isort>=5.0",
            "mypy>=1.0",
            "flake8>=5.0",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: Apache Software License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
    keywords=["openai", "codex", "sdk", "python", "api"],
    license="Apache-2.0",
)
