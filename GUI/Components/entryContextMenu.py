import tkinter as tk

from GUI.customTheme import HSDDarkTheme


def add_context_menu(entry):
    """Right-click menu (Cut / Copy / Paste / Select all) for a text box: Tk has none by default on Windows."""
    menu = tk.Menu(entry, tearoff=0,
                   background=HSDDarkTheme.BG_LIGHT, foreground=HSDDarkTheme.FG_PRIMARY,
                   activebackground=HSDDarkTheme.ACCENT_PRIMARY, activeforeground=HSDDarkTheme.FG_PRIMARY,
                   disabledforeground=HSDDarkTheme.FG_DISABLED)

    def edit(virtual_event, changes_text=True):
        entry.event_generate(virtual_event)
        # lets boxes that react to typing (e.g. the search filter) see the change
        if changes_text:
            entry.event_generate("<KeyRelease>")

    def select_all():
        entry.select_range(0, tk.END)
        entry.icursor(tk.END)

    menu.add_command(label="Cut", command=lambda: edit("<<Cut>>"))
    menu.add_command(label="Copy", command=lambda: edit("<<Copy>>", changes_text=False))
    menu.add_command(label="Paste", command=lambda: edit("<<Paste>>"))
    menu.add_separator()
    menu.add_command(label="Select all", command=select_all)

    def show(event):
        entry.focus_set()
        state = tk.NORMAL if entry.selection_present() else tk.DISABLED
        menu.entryconfigure("Cut", state=state)
        menu.entryconfigure("Copy", state=state)
        menu.tk_popup(event.x_root, event.y_root)
        menu.grab_release()

    entry.bind("<Button-3>", show)
    return menu
