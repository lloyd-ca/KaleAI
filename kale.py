from datetime import datetime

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
    elif command == "joke":
        return "Knock Knock"
    elif command in == ("Who's there', "whos there", "who"):
        return "Lettuce."
    elif command == "lettuce who":
        return "Lettuce in, it's freezing out here!"
    else:
        return "Not quite there yet."


print("Kale online. Type 'bye' to quit.")

while True:
    command = input("You: ")
    if command.lower().strip() == "bye":
        print("Kale: In a bit.")
        break
    print("Kale:", reply(command))


