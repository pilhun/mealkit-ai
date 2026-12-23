from src.api.llm_api import ask_llm
import src.db.aichat as aichat


def app():

    user_id = "MG"

    while True:
        question = input("Input: ")
        # 히스토리 데이터 조회 
        # user_id 히스토리만 가지고 온다
        history = aichat.list_chat(user_id, 10)

        prompt = f""" 
            너는 한국말을 잘하는 도우미야
            다음 질문에 대해 친절하게 답변해줘:
            {question}
            대화 히스토리는 {history}를 반영해서 꼭 일관되게 답변해줘.
        """
        # Dictionary
        answer = ask_llm(prompt, "openai")
        # 데이터베이스에 저장 
        aichat.create_chat(user_id, question, answer['answer'],answer['model'] )

        print(f"모델: {answer['model']}")
        print(f"답변: {answer['answer']}")

if __name__ == "__main__":
    app()