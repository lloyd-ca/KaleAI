# window.py - Kale's own window: the logo, what Kale's doing, and the conversation.
#
# Having a real window (not a terminal) is what puts Kale's icon in the taskbar.
# The window only shows things: all the listening and thinking happens in a
# background thread, which sends updates here through a queue.
import queue
import tkinter as tk

import settings

ASSETS = settings.PROJECT_DIR / "assets"
PAPER = "#ECEAE3"      # the logo's background colour
INK = "#2E5234"        # the logo's dark green
LEAF = "#5E9E4A"
SOFT = "#7A8574"
STATUS_COLOURS = {"Listening": LEAF, "Still listening...": LEAF, "Listening to you...": "#C9862B",
                  "Thinking...": "#C9862B", "Speaking...": "#3B7DB8"}


class KaleWindow:
    def __init__(self, on_typed, on_close):
        import tkinter.font
        self.updates = queue.Queue()
        self.on_typed = on_typed
        self.on_close = on_close
        self.root = tk.Tk(className="kale")   # className sets WM_CLASS, which the taskbar matches to the icon
        self.root.title("Kale")
        family = tkinter.font.nametofont("TkDefaultFont").actual()["family"]
        self.root.configure(bg=PAPER)
        self.root.geometry("440x640")
        self.root.minsize(360, 480)
        self._icons = [tk.PhotoImage(file=str(ASSETS / f"kale-icon-{s}.png")) for s in (256, 64, 48, 32, 16)]
        self.root.iconphoto(True, *self._icons)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        self._logo = tk.PhotoImage(file=str(ASSETS / "kale-logo-320.png"))
        tk.Label(self.root, image=self._logo, bg=PAPER, bd=0).pack(pady=(14, 2))

        row = tk.Frame(self.root, bg=PAPER)
        row.pack(pady=(0, 10))
        self.dot_canvas = tk.Canvas(row, width=14, height=14, bg=PAPER, highlightthickness=0)
        self.dot_canvas.pack(side="left")
        self.dot = self.dot_canvas.create_oval(2, 2, 12, 12, fill=SOFT, outline="")
        self.status_text = tk.Label(row, text="Starting up...", fg=INK, bg=PAPER, font=(family, 12, "bold"))
        self.status_text.pack(side="left", padx=(4, 0))

        typing = tk.Frame(self.root, bg=PAPER)
        typing.pack(side="bottom", fill="x", padx=16, pady=12)
        self.entry = tk.Entry(typing, font=(family, 11), relief="flat", highlightthickness=1,
                              highlightbackground="#D6D3C8", highlightcolor=LEAF)
        self.entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.entry.bind("<Return>", self._send)
        tk.Button(typing, text="Send", command=self._send, bg=LEAF, fg="white", activebackground=INK,
                  activeforeground="white", relief="flat", padx=14).pack(side="left", padx=(8, 0), ipady=3)
        box = tk.Frame(self.root, bg="white", highlightbackground="#D6D3C8", highlightthickness=1)
        box.pack(fill="both", expand=True, padx=16)
        self.chat = tk.Text(box, wrap="word", bg="white", fg="#222", bd=0, padx=12, pady=10,
                            font=(family, 11), state="disabled", cursor="arrow", height=8)
        self.chat.pack(fill="both", expand=True)
        self.chat.tag_configure("you", foreground="#444", spacing1=8)
        self.chat.tag_configure("kale", foreground=INK, font=(family, 11, "bold"), spacing1=2)
        self.chat.tag_configure("note", foreground=SOFT, font=(family, 9, "italic"), spacing1=4)

        self.root.after(100, self._check_updates)

    # These two can be called from ANY thread: they just leave a note in the queue.
    def log(self, line: str):
        self.updates.put(("log", line))

    def status(self, text: str):
        self.updates.put(("status", text))

    def _check_updates(self):
        while not self.updates.empty():
            kind, value = self.updates.get_nowait()
            if kind == "status":
                self.status_text.configure(text=value)
                self.dot_canvas.itemconfigure(self.dot, fill=STATUS_COLOURS.get(value, SOFT))
            else:
                self._add_line(value)
        self.root.after(100, self._check_updates)

    def _add_line(self, line: str):
        if line.startswith("You: "):
            text, tag = "You: " + line[5:], "you"
        elif line.startswith("Kale: "):
            text, tag = "Kale: " + line[6:], "kale"
        else:
            text, tag = line, "note"
        self.chat.configure(state="normal")
        self.chat.insert("end", text + "\n", tag)
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _send(self, event=None):
        text = self.entry.get().strip()
        if text:
            self.entry.delete(0, "end")
            self.on_typed(text)

    def _close(self):
        self.on_close()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
