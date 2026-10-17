"""Macro layouts: the structural rules that differ between macro systems.

A plan picks one with "layout" (default "classic"):

- classic: the system in spec/ (01-08). Shared Hub/Chat/Emotes books, Common in
  Set 10, slot 10 navigates (V11/V12 as written in 02 §4).
- center: data/center/LAYOUT.md. No shared books. Social (Set 9) and Common
  (Set 10) are in every book, the most used actions sit in the middle of each
  bar, Ctrl 10 / Alt 10 target and Alt 1 jumps to Travel (Set 8).

Everything else (line rules, equipsets, game files, remaps) is shared.
"""
import copy

HOME = {"title": "Home", "lines": ["/macro set 1"]}


class Layout:
    def __init__(self, name, shared, sections):
        self.name = name
        self.shared = shared        # {set number: (data file, label)}, injected into every book
        self.sections = sections    # shared-book section keys the plan must place

    def skeleton(self, job, number, shared):
        raise NotImplementedError


class Classic(Layout):
    def skeleton(self, job, number, shared):
        from .load import skeleton_book  # load imports this module
        return skeleton_book(job)


class Center(Layout):
    TRAVEL_SET = 8
    LIBRARY = (1, 5, 6, 7)          # Set 1 is the copy of Set 5 in use
    LIBRARY_REF = 5
    SUB_ALT = range(1, 5)           # Alt 2-5 hold the sub job; they differ per library set
    SET_NAMES = {1: "Live combat", 2: "Job extras", 3: "Role tactics", 4: "Content",
                 5: "Library A", 6: "Library B", 7: "Library C", 8: "Travel & gear"}

    def fixed(self, set_no, shared):
        """The slots every job-book set must carry: {(row, index): macro}."""
        common = shared[10]
        return {
            ("ctrl", 9): common["ctrl"][9],
            ("alt", 9): common["alt"][9],
            ("alt", 0): HOME if set_no == self.TRAVEL_SET else common["alt"][0],
        }

    def skeleton(self, job, number, shared):
        sets = []
        for n in range(1, 10 - len(self.shared) + 1):
            s = {"set": n, "name": "Skeleton", "purpose": "Targeting and travel only.",
                 "ctrl": [None] * 10, "alt": [None] * 10}
            for (row, i), macro in self.fixed(n, shared).items():
                s[row][i] = copy.deepcopy(macro)
            sets.append(s)
        return {"book": number, "name": job, "sets": sets}


LAYOUTS = {
    "classic": Classic("classic", {10: ("common.json", "Common")}, ("hub", "chat", "emotes")),
    "center": Center("center", {9: ("social.json", "Social"), 10: ("common.json", "Common")}, ()),
}


def get(name):
    return LAYOUTS[name]
