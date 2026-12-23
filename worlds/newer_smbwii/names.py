"""Human-readable course slots shared by location names and entrance hints."""
LEVEL_NUMBERS = {
    20: 'A', 21: 'Tower', 22: 'Tower 2', 23: 'Castle', 24: 'Fortress',
    25: 'Keep', 26: 'Train', 27: 'Airship', 37: 'Shop', 38: 'Challenge House',
    39: 'Red Switch', 40: 'Blue Switch', 41: 'Yellow Switch', 42: 'Green Switch',
}


def course_label(row):
    number = LEVEL_NUMBERS.get(row['display_level'], str(row['display_level']))
    return f"{row['display_world']:X}-{number} {row['name']}"
