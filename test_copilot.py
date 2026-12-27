def count_words(text):
    """Return the number of words in the text."""
    if text is None:
        return 0
    text = text.strip()
    if not text:
        return 0
    return len(text.split())