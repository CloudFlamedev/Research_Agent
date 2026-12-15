import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_groq import ChatGroq


# Find project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Locate .env file
ENV_FILE = PROJECT_ROOT / ".env"

# Load environment variables
load_dotenv(dotenv_path=ENV_FILE)

# Get Groq API key
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found in .env file")


# Initialize Groq LLM
llm = ChatGroq(

    model="openai/gpt-oss-20b",

    api_key=api_key,

    temperature=0,

    max_retries=2,

    timeout=30
)