"""A brain of brains (M40–M41): every folder is a brain built exactly like the big one.

The whole KBOS is the root brain. Each project folder is a brain inside it, each subfolder a brain inside that, down
to folders with files. Every brain has the same twelve regions doing the same jobs, with lit neurons that are its real
items and activity from its own events. Only its size differs: how much its folder holds.

    scope.py   brain ids, the scope an event belongs to, SQL filters for one brain
    tree.py    a brain's child brains (subfolders) and breadcrumbs, built lazily
    stats.py   /api/brain's numbers for one brain (the root returns exactly today's)
    senses.py  what a brain sees, hears, touches, tastes and smells: its latest real items (M41)
    nerves.py  connections between sibling brains (M41)
    reflect.py optional background thinking on a local model, off by default (M41)
"""

ROOT = "all"
