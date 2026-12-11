from setuptools import setup, find_packages

setup(
    name="auditbot",
    version="1.0.0",
    description="DB-Doctor: Autonomous Self-Healing Relational Database Schema Agent",
    author="Muhammad Ihsan Abdullah, Nur Ramadhani Arifianto, Anung Anandhita Cahyadi, Adam Mutaqien Hartopo, Alfadhil Saktia Tiswa",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "streamlit>=1.32.0",
        "sqlalchemy>=2.0.0",
        "psycopg2-binary>=2.9.0",
        "pymysql>=1.1.0",
        "langchain-community>=0.2.0",
        "langchain-openai>=0.1.0",
        "openai>=1.0.0",
        "python-dotenv>=1.0.0",
        "sqlparse>=0.5.0",
    ],
    entry_points={
        "console_scripts": [
            "dbdoc=ui.app:main",
        ],
    },
)
