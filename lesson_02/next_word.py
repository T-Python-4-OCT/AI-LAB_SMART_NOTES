"""Learn word pairs and generate up to eight more tokens."""

import argparse
import random
from collections import Counter

ORIGINAL = """
the cat sat on the mat . the dog sat on the sofa .
the cat likes fish . the dog likes the ball .
a student likes python . a student writes code on the laptop .
the teacher likes clean code . the teacher writes on the board .
"""
EXTRA = """
the robot writes notes .
the robot reads books .
the robot likes puzzles .
"""


def learn(text):
    words = text.split()
    next_words = {}
    for word, following in zip(words, words[1:]):
        next_words.setdefault(word, []).append(following)
    return next_words


def generate(next_words, start="the", frequent=False):
    sentence = [start]
    for _ in range(8):
        choices = next_words.get(sentence[-1])
        if not choices:
            break
        if frequent:
            word = Counter(choices).most_common(1)[0][0]
        else:
            word = random.choice(choices)
        sentence.append(word)
    return " ".join(sentence)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extra", action="store_true")
    parser.add_argument("--start", default="the")
    parser.add_argument("--frequent", action="store_true")
    args = parser.parse_args()
    pairs = learn(ORIGINAL + EXTRA if args.extra else ORIGINAL)
    print("After 'the' I have seen:", pairs["the"])
    print(generate(pairs, args.start, args.frequent))
