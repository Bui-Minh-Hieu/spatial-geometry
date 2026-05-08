import os
import json
from google import genai
from google.genai import types
from core.utils.schema_v2 import ProblemSchema
from core.utils.prompt_templates_v3 import PARSER_SYSTEM_PROMPT
from django.conf import settings

class ReaderAgent:
    def __init__(self, api_key=None):
        self.api_key = api_key or settings.GEMINI_API_KEY
        if not self.api_key:
            raise ValueError("Thiếu GEMINI_API_KEY trong settings")
        self.client = genai.Client(api_key=self.api_key)

    def parse_problem(self, problem_text: str) -> ProblemSchema:
        try:
            response = self.client.models.generate_content(
                # model='gemini-3.1-flash-lite-preview',
                model='gemini-2.5-flash-lite',
                contents=f"Đề bài:\n{problem_text}",
                config=types.GenerateContentConfig(
                    system_instruction=PARSER_SYSTEM_PROMPT,
                    temperature=0.0,
                    response_mime_type="application/json"
                )
            )
            data_dict = json.loads(response.text)
            schema_obj = ProblemSchema(**data_dict)
            return schema_obj
        except Exception as e:
            raise Exception(f"Lỗi Tầng 1 (Reader Agent): {e}")

