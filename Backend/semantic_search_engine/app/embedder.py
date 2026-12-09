MODEL_NAME = "all-MiniLM-L6-v2"
model = None


def _get_model():
    global model
    if model is None:
        # Load only on first inference, pin CPU execution, and never fetch a
        # model from the network at runtime.
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(MODEL_NAME, device="cpu", local_files_only=True)
    return model

def generate_embedding(text):

    embedding = _get_model().encode(text)

    return embedding.tolist()
