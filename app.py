"""The desktop app you give to people. Contains no secrets."""
import json
import queue
import threading
import tkinter as tk
import urllib.error
import urllib.request

SERVER_URL = "http://127.0.0.1:8000/chat"   # change to your online URL later

history = []
answers = queue.Queue()


def ask(messages):
    request = urllib.request.Request(
        SERVER_URL,
        data=json.dumps({"messages": messages}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "MyAIChat/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=100) as response:
            answers.put((True, json.load(response)["reply"]))
    except urllib.error.HTTPError as error:
        try:
            answers.put((False, str(json.load(error)["detail"])))
        except Exception:
            answers.put((False, f"Server error {error.code}"))
    except Exception:
        answers.put((False, "Can't reach the server. Check your internet and retry."))


BG, PANEL, MINE, TEXT, MUTED = "#0f0f10", "#1c1c1f", "#2f2f35", "#ffffff", "#8b8b93"
FONT = ("Segoe UI", 11)
messages = []   # [who, text] pairs shown on screen
busy = False
stick = True    # follow new text unless you scroll up


def rounded(canvas, x1, y1, x2, y2, r, **options):
    points = [x1+r, y1, x2-r, y1, x2, y1, x2, y1+r, x2, y2-r, x2, y2,
              x2-r, y2, x1+r, y2, x1, y2, x1, y2-r, x1, y1+r, x1, y1]
    return canvas.create_polygon(points, smooth=True, **options)


def copy(text):
    root.clipboard_clear()
    root.clipboard_append(text)


def draw():
    chat.delete("all")
    width, y = chat.winfo_width(), 16
    if not messages:
        chat.create_text(width / 2, chat.winfo_height() / 2, text="What's on your mind?",
                         fill=MUTED, font=("Segoe UI", 18))
    for index, (who, text) in enumerate(messages):
        mine = who == "You"
        tag = f"m{index}"
        item = chat.create_text(0, y + 10, text=text, anchor="nw", font=FONT, tags=tag,
                                width=int(width * (0.7 if mine else 0.85)),
                                fill="#ff8080" if who == "Error" else TEXT)
        x1, y1, x2, y2 = chat.bbox(item)
        if mine:   # move to the right side
            shift = width - 30 - x2
            chat.move(item, shift, 0)
            x1, x2 = x1 + shift, x2 + shift
        else:
            chat.move(item, 30 - x1, 0)
            x1, x2 = 30, x2 + 30 - x1
        if mine:
            bubble = rounded(chat, x1 - 14, y1 - 10, x2 + 14, y2 + 10, 18, fill=MINE, tags=tag)
            chat.tag_lower(bubble, item)
        chat.tag_bind(tag, "<Button-3>", lambda e, t=text: copy(t))   # right-click copies
        y = y2 + 30
    chat.config(scrollregion=(0, 0, width, max(y, chat.winfo_height())))
    if stick:
        chat.yview_moveto(1)


def scroll(pixels):
    global stick
    chat.yview_scroll(int(pixels), "units")
    stick = chat.yview()[1] >= 0.999


def wheel(event):
    if event.delta:
        scroll(-60 if event.delta > 0 else 60)


def touchpad(event):
    dy = event.delta & 0xFFFF
    if dy >= 0x8000:
        dy -= 0x10000
    scroll(-dy)


def drag(event):
    global stick
    chat.scan_dragto(0, event.y, gain=1)
    stick = chat.yview()[1] >= 0.999


def type_out(full, shown=0):
    global busy
    shown += max(2, len(full) // 250)   # long answers type faster
    messages[-1][1] = full[:shown]
    draw()
    if shown < len(full):
        root.after(16, type_out, full, shown)
    else:
        busy = False


def send(event=None):
    global busy, stick
    text = entry.get().strip()[:4000]
    if not text or busy:
        return
    busy, stick = True, True
    entry.delete(0, "end")
    history.append({"role": "user", "content": text})
    messages.extend([["You", text], ["AI", "●"]])
    draw()
    threading.Thread(target=ask, args=(history[-19:],), daemon=True).start()


def check_answers():
    if not answers.empty():
        ok, text = answers.get()
        messages[-1] = ["AI" if ok else "Error", ""]
        if ok:
            history.append({"role": "assistant", "content": text[:4000]})
        else:
            history.pop()
        type_out(text)
    root.after(100, check_answers)


def draw_bar(event=None):
    width = bar.winfo_width()
    bar.delete("all")
    rounded(bar, 16, 4, width - 16, 56, 26, fill=PANEL)
    bar.create_window(36, 30, window=entry, anchor="w", width=width - 112)
    rounded(bar, width - 64, 10, width - 24, 50, 20, fill=TEXT, tags="send")
    bar.create_text(width - 44, 29, text="↑", fill=BG, font=("Segoe UI", 16, "bold"), tags="send")
    bar.tag_bind("send", "<Button-1>", send)


root = tk.Tk()
root.title("My AI Chat")
root.geometry("640x720")
root.minsize(420, 400)
root.configure(bg=BG)

bar = tk.Canvas(root, height=70, bg=BG, highlightthickness=0)
bar.pack(side="bottom", fill="x")
chat = tk.Canvas(root, bg=BG, highlightthickness=0)
chat.pack(fill="both", expand=True)
entry = tk.Entry(bar, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
                 highlightthickness=0, font=("Segoe UI", 12))

entry.bind("<Return>", send)
bar.bind("<Configure>", draw_bar)
chat.bind("<Configure>", lambda e: draw())
root.bind_all("<MouseWheel>", wheel)
try:
    root.bind_all("<TouchpadScroll>", touchpad)   # newer Python versions
except tk.TclError:
    pass
chat.bind("<ButtonPress-1>", lambda e: chat.scan_mark(0, e.y))
chat.bind("<B1-Motion>", drag)
root.bind("<Prior>", lambda e: scroll(-300))   # Page Up
root.bind("<Next>", lambda e: scroll(300))     # Page Down
chat.config(yscrollincrement=1)

try:   # dark title bar on Windows
    import ctypes
    root.update()
    window = ctypes.windll.user32.GetParent(root.winfo_id())
    ctypes.windll.dwmapi.DwmSetWindowAttribute(window, 20, ctypes.byref(ctypes.c_int(1)), 4)
except Exception:
    pass

entry.focus()
check_answers()
root.mainloop()
