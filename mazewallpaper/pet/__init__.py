"""The desktop pet: an optional little creature that lives on the desktop.

brain.py   what the pet does — physics, moods, games. No Qt, so it is tested
           by running it.
maze.py    the maze game's rules, also without Qt.
app.py     the background process that shows it (`maze-wallpaper --pet-run`).
sense.js   a small KWin script telling the pet where the cursor, the windows
           and the panels are. Positions only, never titles or contents.
"""
