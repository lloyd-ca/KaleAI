from datetime import datetime
from brain import think

def reply(command):
    command = command.lower().strip()

    if command in("hello", "hi", "yo"):
        return "Alright! What do you need?"
    elif command == "time":
        return "It's " + datetime.now().strftime("%H:%M")
    elif command == "date":
        return "It's " + datetime.now().strftime("%A %d %B")
    elif command == "who are you":
        return "I'm Kale, Mk1. Still learning."
    else:
        return "Not quite there yet."


print("Kale online. Type 'bye' to quit.")

while True:
    command = input("You: ")
    if command.lower().strip() == "bye":
        print("Kale: In a bit.")
        break
    try:
        answer = think(command)
    except Exception:
        answer = reply(command) + " (offline mode)"
    print("Kale:", answer)


