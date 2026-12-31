"""What the demo video shows, step by step (used by record.py)."""

TALLEST_BAR = """(() => { const cols = [...document.querySelectorAll('#play .pcol')];
  return cols.reduce((a, c) => ((c.querySelector('i')?.offsetHeight || 0) > (a.querySelector('i')?.offsetHeight || 0) ? c : a), cols[0]); })()"""


def run(b, click, hover, scroll, mark, sleep):
    def key(name):
        b.js(f"document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {{key: '{name}', bubbles: true}}))")
        sleep(0.7)

    sleep(2.5)
    mark("hub")                            # the last game, cloud saves, week, achievements, captures
    key("ArrowRight")
    key("ArrowDown")
    mark("hub-keys")
    click(".nav-tab[data-page=games]", None, pause=1.6)
    mark("games")                          # cards with scores and the state of each game
    # another PC played Lantern Keep: get its newer saves
    click("button.btn.small", "Download", pause=3)
    mark("downloaded")
    # your play: this week, streak, the last 30 days (hover a day)
    click(".nav-tab[data-page=play]", None, pause=1.4)
    b.js(f"__demo.point({TALLEST_BAR})")
    sleep(2.4)
    mark("play")
    b.js(f"__demo.leave({TALLEST_BAR})")
    click(".nav-tab[data-page=games]", None, pause=1.2)
    # a game's page: playtime by PC, scores, how long players usually play
    click("article.card", "Starfall Outpost", pause=2.5)
    mark("detail")
    hover(".pcs", None, pause=1.8)
    hover(".usual", None, pause=2)
    mark("usual")
    # other save folders found through Ludusavi's list: one click to sync them too
    hover(".extra .xrow", "AppData", pause=1.4)
    click(".extra button.btn", "Sync these too", pause=1.6)
    mark("extra-confirm")
    click("dialog[open] button.btn.primary", "Sync them", pause=3.2)
    mark("extra-synced")
    # one-click restore of an older version
    click("button.btn.small.go", "Restore", pause=1.6)
    mark("restore-confirm")
    click("dialog[open] button.btn.primary", "Restore", pause=3)
    mark("restored")
    # achievements: the easiest ones left, sorted by rarity
    click("button.tab", "Achievements", pause=2.6)
    mark("achievements")
    click(".tabs.small .tab", "Rarest", pause=2.2)
    mark("rarest")
    click("button.tab", "Play history", pause=3)
    mark("history")
    b.js("document.querySelector('#detail').close()")
    sleep(1)
    # the whole page in Portuguese too
    click(".nav-tab[data-page=system]", None, pause=1.6)
    mark("system")
    hover(".lang button", "Português", pause=0.6)
    b.pause()                              # the page reloads in Portuguese: don't film the reload
    click(".lang button", "Português", pause=4)
    b.js("location.hash = '/hub'")
    sleep(1)
    b.resume()
    sleep(3)
    mark("portuguese")
    sleep(1)
