def count_words(text):
    """Return the number of words in the text."""
    if text is None:
        return 0
    words = text.split()
    return len(words)


print(count_words("Hello Abdullah"))
print(count_words(""))

print(count_words(None))