from llama_cpp import Llama
from app.personality import LUNA_SYSTEM_PROMPT

llm = None
model_path = None

def load_model(path):
    global llm, model_path
    model_path = path
    llm = Llama(
        model_path=path,
        n_ctx=4096,
        n_threads=4,
        verbose=False
    )
    return True

def is_model_loaded():
    return llm is not None

def generate_response(history, on_token=None):
    if llm is None:
        return "No model loaded."

    messages = [{"role": "system", "content": LUNA_SYSTEM_PROMPT}] + history

    response_text = ""
    for chunk in llm.create_chat_completion(
        messages=messages,
        max_tokens=512,
        temperature=0.8,
        stream=True
    ):
        delta = chunk["choices"][0]["delta"]
        if "content" in delta:
            token = delta["content"]
            response_text += token
            if on_token:
                on_token(token)

    return response_text