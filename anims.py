"""Which frames of the sprite sheet make up each animation, per cat.

Each entry:  name -> (list of (sheet_row, frame_index), fps, mode)
mode: loop | pingpong | once.  Edit freely to retune the animations.
"""


def seq(row, idxs):
    return [(row, i) for i in idxs]


def common(jump, carried):
    return {
        "jump_rise": (seq("jump", [jump[0]]), 1, "loop"),
        "jump_peak": (seq("jump", [jump[1]]), 1, "loop"),
        "jump_fall": (seq("jump", [jump[2]]), 1, "loop"),
        "jump_land": (seq("jump", [jump[3]]), 7, "once"),
        "carried": (seq("jump", [carried]), 1, "loop"),
    }


CONFIG = {
    "brown": {
        "idle": (seq("idle", [2, 3]), 2.2, "pingpong"),
        "blink": (seq("idle", [3, 4, 4, 3]), 8, "once"),
        "walk": (seq("walk", range(6)), 8, "loop"),
        "run": (seq("run", range(5)), 10, "loop"),
        "sit_down": (seq("sit", [0, 1, 2, 3]), 5.5, "once"),
        "stand_up": (seq("sit", [3, 2, 1, 0]), 6, "once"),
        "sit": (seq("sit", [3, 4]), 1.4, "pingpong"),
        "sleep": (seq("sleep", range(5)), 1.4, "pingpong"),
        "jump_wind": (seq("jump", [0, 1]), 9, "once"),
        "play": (seq("play", range(4)), 5.5, "loop"),
        "stretch": (seq("stretch", [1, 2, 3, 4, 4, 3, 2]), 4.5, "once"),
        **common((2, 3, 4, 5), 3),
    },
    "silver": {
        "idle": (seq("idle", [2, 3, 4, 5]), 2.5, "pingpong"),
        "blink": (seq("idle", [3, 1, 1, 3]), 8, "once"),
        "walk": (seq("walk", range(6)), 8, "loop"),
        "run": (seq("run", range(5)), 10, "loop"),
        "sit_down": (seq("idle", [0]) + seq("sit", [0]), 4, "once"),
        "stand_up": (seq("sit", [0]) + seq("idle", [0, 3]), 5, "once"),
        "sit": (seq("sit", [1, 2, 4, 3]), 1.2, "pingpong"),
        "sleep": (seq("sleep", range(6)), 1.4, "pingpong"),
        "jump_wind": (seq("jump", [0, 0]), 9, "once"),
        "play": (seq("play", range(6)), 5.5, "loop"),
        "stretch": (seq("stretch", [1, 2, 3, 4, 4, 3, 2]), 4.5, "once"),
        **common((1, 3, 4, 5), 3),
    },
}
