"""
Canonical target disease codes.

Preserves existing database disease identifiers
while standardizing analytics output.
"""

TARGET_DISEASE_ALIASES = {
    "DENGUE": (
        "DENGUE",
        "DENG",
    ),

    "ARI": (
        "ARI",
    ),

    "ILI": (
        "ILI",
    ),

    "DIARRHEA_GASTROENTERITIS": (
        "DIARRHEA_GASTROENTERITIS",
        "GE",
    ),
}


DATABASE_TARGET_CODES = tuple(
    alias
    for aliases in TARGET_DISEASE_ALIASES.values()
    for alias in aliases
)


ALIAS_TO_CANONICAL = {
    alias: canonical
    for canonical, aliases
    in TARGET_DISEASE_ALIASES.items()
    for alias in aliases
}


def canonical_disease_code(value):

    code = str(value or "").strip().upper()

    return ALIAS_TO_CANONICAL.get(code, code)


def database_codes_for(value):

    canonical = canonical_disease_code(value)

    return TARGET_DISEASE_ALIASES.get(
        canonical,
        (canonical,)
    )
