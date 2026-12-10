def extract_text(text_bytes: bytes) -> str:
    try:
        return text_bytes.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("Text must be valid UTF-8.") from error
