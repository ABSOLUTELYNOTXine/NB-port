EXCLUDED_NON_MOB_ITEMS = frozenset({
    "binoculars",
    "guide_book",
    "ink_blaster",
    "machete",
    "saber_tooth_dagger",
    "sticky_hand",
    "sticky_hand_green",
    "sticky_hand_orange",
    "sticky_hand_purple",
    "sticky_hand_red",
    "sticky_tendril"
})

EXCLUDED_SOUND_EVENT_PREFIXES = (
    "info_book.",
    "binoculars.",
    "ink_blaster.",
    "item.ink_blaster.",
    "item.machete.",
    "item.saber_tooth_dagger.",
    "item.sticky_hand."
)

EXCLUDED_PARTICLE_IDS = frozenset({
    "downrays",
    "downrays_emitter",
    "godrays",
    "godrays_emitter",
    "underwater_rays"
})


def is_excluded_non_mob_item(identifier):
    if not isinstance(identifier, str):
        return False
    path = identifier.split(":", 1)[-1].replace(".", "/")
    return path in EXCLUDED_NON_MOB_ITEMS or path.startswith("suspicious_stew/")


def is_excluded_sound_event(identifier):
    if not isinstance(identifier, str):
        return False
    path = identifier.split(":", 1)[-1]
    return path.startswith(EXCLUDED_SOUND_EVENT_PREFIXES)


def is_excluded_texture_path(relative_path):
    parts = tuple(str(part).lower() for part in relative_path.parts)
    if "0_book" in parts or "attachable" in parts:
        return True
    if "items" in parts and relative_path.stem.lower() in EXCLUDED_NON_MOB_ITEMS:
        return True
    if "particle" in parts and relative_path.name.lower() in {
        "godrays.png", "downrays.png", "underwater_rays.png", "shooting_star opaque.png"
    }:
        return True
    return False
