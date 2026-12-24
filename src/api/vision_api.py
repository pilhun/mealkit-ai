import os

from dotenv import load_dotenv

load_dotenv(override=True)


def ask_gemini_image(prompt: str, image: bytes, mime: str) -> dict:
    # 1. 사진 한 장과 지시문을 Gemini에 보내 텍스트 답을 받기 위한 코드 (사진은 저장하지 않음)
    from google import genai
    from google.genai import types

    model = os.getenv("GEMINI_MODEL", "").strip()
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not model or not key:
        raise RuntimeError("GEMINI_MODEL과 GEMINI_API_KEY를 설정하세요.")
    with genai.Client(api_key=key, http_options=types.HttpOptions(timeout=40000)) as client:
        response = client.models.generate_content(
            model=model,
            contents=[types.Part.from_bytes(data=image, mime_type=mime), prompt],
            config=types.GenerateContentConfig(max_output_tokens=600),
        )
    answer = response.text
    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("모델의 텍스트 응답이 없습니다.")
    return {"model": model, "answer": answer}
