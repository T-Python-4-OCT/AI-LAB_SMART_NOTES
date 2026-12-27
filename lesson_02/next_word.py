"""A tiny "language model": it learns which word follows which."""

import random

text = """
the cat sat on the mat . the dog sat on the sofa .
the cat likes fish . the dog likes the ball .
a student likes python . a student writes code on the laptop .
the teacher likes clean code . the teacher writes on the board .
django sends the page to the browser .
django reads the note from the database .
django likes clean code .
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

START_WORD = "django"


# 2. Write: start with one word and keep choosing a next word.
def write_sentence(choose):
    word = START_WORD
    sentence = [word]
    for i in range(8):
        if word not in next_words:
            break
        word = choose(next_words[word])
        sentence.append(word)
    return " ".join(sentence)


def most_common(options):
    return max(options, key=options.count)


# Random choice: a different sentence almost every time.
for i in range(3):
    print("Random:     ", write_sentence(random.choice))

# Most common word: the same sentence every time.
for i in range(3):
    print("Most common:", write_sentence(most_common))
