import json
import os
from urllib.request import Request, urlopen

from dotenv import load_dotenv

load_dotenv(override=True)  # .env 값이 터미널에 남은 예전 값보다 우선 (12-23 관리자 ID 문제)


def ask_llm(prompt, provider="openai"):
    if not prompt.strip():
        raise ValueError("모델에 보낼 문장을 입력하세요.")
    if provider == "openai":
        from openai import OpenAI
        model = os.getenv("OPENAI_MODEL", "").strip()
        key = os.getenv("OPENAI_API_KEY", "").strip()
        if not model or not key:
            raise RuntimeError("OPENAI_MODEL과 OPENAI_API_KEY를 설정하세요.")
        client = OpenAI(api_key=key, timeout=45, max_retries=0)
        response = client.responses.create(model=model, input=prompt, max_output_tokens=1200, store=False)
        if getattr(response, "status", None) == "incomplete":
            raise RuntimeError("모델 응답이 출력 한도에서 중단됐습니다.")
        answer = response.output_text
    elif provider == "gemini":
        from google import genai
        from google.genai import types
        model = os.getenv("GEMINI_MODEL", "").strip()
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if not model or not key:
            raise RuntimeError("GEMINI_MODEL과 GEMINI_API_KEY를 설정하세요.")
        with genai.Client(api_key=key, http_options=types.HttpOptions(timeout=30000)) as client:
            response = client.models.generate_content(model=model, contents=prompt,
                config=types.GenerateContentConfig(max_output_tokens=1200))
            candidates = getattr(response, "candidates", None)
            if candidates:
                reason = getattr(candidates[0], "finish_reason", None)
                if getattr(reason, "name", str(reason)) == "MAX_TOKENS":
                    raise RuntimeError("모델 응답이 출력 한도에서 중단됐습니다.")
            answer = response.text
    elif provider in ("qwen", "kt"):
        models = {"qwen": "qwen2.5:0.5b", "kt": "hf.co/mykor/Midm-2.0-Mini-Instruct-gguf:Q4_K_M"}
        model = models[provider]
        port = os.getenv("OLLAMA_PORT", "11434").strip()
        if not port.isascii() or not port.isdecimal() or not 1 <= int(port) <= 65535:
            raise ValueError("OLLAMA_PORT는 1~65535 정수입니다.")
        body = {"model": model, "prompt": prompt, "stream": False, "options": {"num_predict": 1200}}
        request = Request(f"http://127.0.0.1:{port}/api/generate",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=180) as response:
            result = json.load(response)
        if result.get("done_reason") == "length":
            raise RuntimeError("모델 응답이 출력 한도에서 중단됐습니다.")
        answer = result["response"]
    else:
        raise ValueError("provider는 openai·gemini·qwen·kt 중 하나입니다.")
    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("모델의 텍스트 응답이 없습니다.")
    return {"model": model, "answer": answer}
