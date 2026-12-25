class Layout:
    """Named panel arrangements, picked from View > Layout.

    Every preset uses the same three panels (Controls, Original Image,
    Processed Preview) - only their position, split direction, and
    (for the controls panel) orientation differ. Inspired by the
    layout-switcher pattern in tools like Unity and Blender, where the
    same panels can be rearranged for different workflows without
    losing or duplicating anything.
    """

    SIDE_BY_SIDE = "Side by Side"
    STACKED = "Stacked (Original over Result)"
    COMPARE_TABS = "Compare (Tabbed)"
    CONTROLS_ON_TOP = "Controls on Top"

    ALL = (SIDE_BY_SIDE, STACKED, COMPARE_TABS, CONTROLS_ON_TOP)

    DEFAULT = SIDE_BY_SIDE

    DESCRIPTIONS = {
        SIDE_BY_SIDE: "Controls on the left, both images side by side.",
        STACKED: "Controls on the left, original above the result - "
                 "useful for tall/portrait images.",
        COMPARE_TABS: "Controls on the left, one image at a time at full "
                      "size - switch with the tabs.",
        CONTROLS_ON_TOP: "Controls span the top, both images fill the "
                         "space below - more room on a wide monitor.",
    }
