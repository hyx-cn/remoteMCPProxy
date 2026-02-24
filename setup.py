"""
MCP Proxy - Model Context Protocol Proxy Server
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="mcp-proxy",
    version="1.0.0",
    author="MCP Proxy Contributors",
    description="A powerful MCP (Model Context Protocol) proxy server supporting both direct and reverse connection modes",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/hyx-cn/mcp-proxy",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Framework :: FastAPI",
    ],
    python_requires=">=3.10",
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "mcp-proxy=src.proxy:main",
            "mcp-connector=src.connector:main",
        ],
    },
    include_package_data=True,
    package_data={
        "": ["*.yaml", "*.env.example"],
    },
)
