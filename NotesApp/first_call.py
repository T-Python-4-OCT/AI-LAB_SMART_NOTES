import anthropic
from dotenv import load_dotenv


def main():
    load_dotenv()
    client = anthropic.Anthropic()
    response = client.messages.create(
        model="claude-opus-5-6",
        max_tokens=2000,
        output_config={"effort": "low"},
        system="You are a friendly Python teacher who explains concepts to beginners.",
        messages=[
            {"role": "user", "content": "Explain Python dictionaries in two sentences."}
        ],
    )

    for block in response.content:
        if block.type == "text":
            print(block.text)
    print("Input tokens:", response.usage.input_tokens)
    print("Output tokens:", response.usage.output_tokens)


if __name__ == "__main__":
    main()
