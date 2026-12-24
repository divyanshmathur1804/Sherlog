"""The one call to the model.

Env: OPENAI_API_KEY (read by the client), OPENAI_MODEL
Both can be set in investigator/.env; variables already exported take precedence.
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(Path(__file__).with_name(".env"))

MODEL = os.environ["OPENAI_MODEL"]
client = OpenAI(timeout=30, max_retries=2)


def diagnose(instructions, input_text):
    return client.responses.create(model=MODEL, instructions=instructions, input=input_text).output_text
