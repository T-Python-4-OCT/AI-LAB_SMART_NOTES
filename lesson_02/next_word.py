"""A tiny "language model": it learns which word follows which."""

import random

text = """
python is fun . python is powerful .
django is built with python .
django makes web development easier .
a student learns python .
a student learns django .
the developer writes python code .
the developer builds django apps .
AI is the future . AI is the revolution .
"""

# 1. Learn: for every word, remember the words that came after it.
words = text.split()
next_words = {}
for i in range(len(words) - 1):
    word = words[i]
    if word not in next_words:
        next_words[word] = []
    next_words[word].append(words[i + 1])

print("After 'the' I have seen:", next_words["the"])

# 2. Write: start with one word and keep choosing a next word.
word = "AI"
sentence = [word]
for i in range(8):
    if word not in next_words:
        break
    word = random.choice(next_words[word])
    sentence.append(word)

print(" ".join(sentence))
