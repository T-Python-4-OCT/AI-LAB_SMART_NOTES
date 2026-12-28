"""نموذج لغوي صغير يتعلم أي الكلمات تأتي بعد بعضها."""

import random

text = """
the cat sat on the mat . the dog sat on the sofa .
the cat likes fish . the dog likes the ball .
a student likes python . a student writes code on the laptop .
the teacher likes clean code . the teacher writes on the board .
"""

# ١. التعلّم: احفظ الكلمات التي ظهرت بعد كل كلمة.
words = text.split()
next_words = {}
for i in range(len(words) - 1):
    word = words[i]
    if word not in next_words:
        next_words[word] = []
    next_words[word].append(words[i + 1])

print("Words seen after 'the':", next_words["the"])

# ٢. الكتابة: ابدأ بكلمة واختر كلمة تالية في كل مرة.
word = "the"
sentence = [word]
for i in range(8):
    if word not in next_words:
        break
    word = random.choice(next_words[word])
    sentence.append(word)

print("Generated sentence:", " ".join(sentence))
