# Testing Kale on your laptop, one stage at a time

Do the steps in order. If a step doesn't work, stop there and send Claude the last ~20 lines of what the terminal printed. Don't skip ahead: later stages build on earlier ones.

**Before you start:** close Firefox and anything heavy. Your laptop only has ~3 GB of RAM.

## 1. Install (one time, ~10 minutes, ~1.5 GB of disk)

```bash
cd ~/kale
bash setup.sh
```
It asks for your laptop password once (to install 4 small system tools).
✅ Ends with `83 passed` and `All set`.

From now on, every new terminal starts with:
```bash
cd ~/kale
source .venv/bin/activate
```

## 2. The brain and memory (typing)

```bash
python kale.py
```
- `what time is it` -> instant answer
- `I've got rugby Tuesdays and Thursdays at half 8` -> Kale should say it's noted
- `bye`, start it again, then: `when's rugby?` -> it remembers
- `what have I been doing for the last hour?` -> lists your windows

✅ Replies are warm, short and clear. (Prefer the dry, sarcastic butler? Set `PERSONALITY_STYLE = "butler"` in `settings.py`.) If every reply ends with "(offline: ...)", read the reason it prints.

## 3. Voice and push-to-talk

```bash
python kale.py --voice
```
✅ You hear "Kale Mark 1, online" in a northern voice.
Press Enter, wait for the chime, say "open the files". Try a question too.

- **No sound?** Check your volume, then run `python -m sounddevice` to list devices.
- **It doesn't hear you?** In that list, find your mic's number and set `MIC_DEVICE = <number>` in `settings.py`.

## 4. Tune the double clap

```bash
python clap.py
```
Double clap: ✅ `*** DOUBLE CLAP ***`. Then type on the keyboard and talk for 30 seconds: ❌ it should NOT trigger.
The `hiss` number shows how "clap-like" a sound is: claps are usually 0.3 or more, talking much lower.
- Claps missed -> raise `CLAP_SENSITIVITY` in `settings.py` (try 1.5)
- Typing or talking triggers it -> lower it (try 0.7)

## 5. Hands-free

```bash
python kale.py --listen
```
Stay quiet for the first second (it measures the room).
- Double clap, then "what time is it?"
- "Yo Kale, open Firefox" (one go, no pause needed)
- After Kale answers, just carry on: "and what's the date?" (no wake word needed for 6 seconds)

## 6. Name anywhere (optional, heavy on the CPU)

In `settings.py`: `ACTIVATION = ["clap", "wakeword", "name"]`
- "wait Kale, what time is it?" -> answers
- "I was telling Tom about Kale" -> stays quiet

## 7. Your uni calendar

Kale reads calendar **subscribe links** (they end in `.ics` or start with `webcal://`). Get whichever of these work:
1. **Timetable:** log in at timetables.manchester.ac.uk and look for "Subscribe", "iCal" or "Add to calendar".
2. **Canvas deadlines:** Canvas -> Calendar -> "Calendar Feed" (bottom right) -> copy the link.
3. **Outlook:** Outlook on the web -> Settings -> Calendar -> Shared calendars -> "Publish a calendar" -> copy the ICS link. (Uni accounts sometimes block this. If the option isn't there, that's why.)

Add them to `.env` on one line, separated by commas:
```
CALENDAR_URLS=https://first-link,https://second-link
```
Then `python kale.py` -> "what've I got tomorrow?"
⚠️ Anyone with these links can see your timetable. They live in `.env`, which never goes on GitHub.

## 8. Gestures

```bash
python gestures.py
```
Your webcam light turns on. Hold each one for about a second:
- 👍 volume up, 👎 volume down, ✋ play/pause, ✌️ next track
- ✊ closes the tab in front (**test this on a spare Firefox tab!**)
- ☝️ wakes Kale (only in `--listen` mode)

Then all together: `python kale.py --listen --gestures`

## 8b. One-click start (Kale's window)

```bash
bash install_shortcuts.sh
```
Kale gets the leaf icon on your desktop and in the Menu, and starts by itself 20 seconds after you log in. It opens in its own window with the logo, and its icon sits in the taskbar. Closing the window stops Kale. Turn the auto-start off any time in **Menu -> Startup Applications**.
If something goes wrong, the details are in `~/.kale/kale.log`.

## 9. Your CV numbers

```bash
python kale.py --stats
```
Copy the table into your README. "You stop -> Kale speaks" is the number people care about.

## 10. Commit

```bash
git add .
git commit -m "Stages 2-6: voice, ears, clap, wake word, intent classifier, memory, activity, calendar, gestures"
git push
```

## 11. Tuning the "Kale" wake word

```bash
python wakeword.py
```
Say "yo Kale" a few times and watch the score. It triggers at 0.5.
- Your "yo Kale" only gets to 0.3 or 0.4 -> set `WAKEWORD_THRESHOLD = 0.3` in `settings.py`
- It jumps up when you're not saying Kale -> raise it to 0.7

Either way, Kale checks the words before it answers, so a false trigger never makes it talk.
