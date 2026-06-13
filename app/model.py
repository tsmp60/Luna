from llama_cpp import Llama
import threading
from app.personality import LUNA_SYSTEM_PROMPT

# Prevent concurrent access to the same Llama instance (not thread-safe)
_generation_lock = threading.Lock()

llm = None
model_path = None

def load_model(path):
    global llm, model_path
    try:
        model_path = path
        llm = Llama(
            model_path=path,
            n_ctx=4096,
            n_threads=4,
            verbose=False
        )
        return True
    except Exception as e:
        print(f"load_model error: {e}")
        llm = None
        return False

def is_model_loaded():
    return llm is not None


def generate_simple(prompt, max_tokens=256, temperature=0.7):
    if llm is None:
        return ""

    try:
        with _generation_lock:
            result = llm.create_chat_completion(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens,
                temperature=temperature,
                stream=False
            )
            return result["choices"][0]["message"]["content"]
    except Exception as e:
        print(f"generate_simple error: {e}")
        return ""


def generate_response(history, on_token=None, extra_system: str = ""):
    if llm is None:
        return "No model loaded."

    system_content = LUNA_SYSTEM_PROMPT
    if extra_system:
        system_content += "\n\n" + extra_system

    messages = [{"role": "system", "content": system_content}] + history

    response_text = ""
    try:
        with _generation_lock:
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
    except Exception as e:
        print(f"generate_response error: {e}")

    return response_text