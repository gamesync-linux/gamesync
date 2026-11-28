"""What the demo video shows, step by step (used by record.py)."""


def run(b, click, hover, scroll, mark, sleep):
    sleep(2.5)
    mark("dashboard")
    # another PC played Lantern Keep: get its newer saves
    click("button.btn.small", "Download", pause=3)
    mark("downloaded")
    # a game's page: save history with screenshots, one-click restore
    click("article.card", "Starfall Outpost", pause=2.5)
    mark("detail")
    hover("button.btn.small.go", "Restore", pause=1.2)
    click("button.btn.small.go", "Restore", pause=1.6)
    mark("confirm")
    click("dialog[open] button.btn.primary", "Restore", pause=3)
    mark("restored")
    click("button.tab", "Achievements", pause=3.5)
    mark("achievements")
    b.js("document.querySelector('#detail').close()")
    sleep(1)
    # add a new game in one click
    scroll(500)
    click("button.btn", "Set up", pause=3.5)
    mark("setup")
    scroll(0, pause=2.5)
    mark("end")
