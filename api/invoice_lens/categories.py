"""Expense categories, and the rule that guesses one from the product code alone."""

from enum import StrEnum


class Category(StrEnum):
    OFFICE = "Office supplies"
    IT = "IT and electronics"
    FURNITURE = "Furniture"
    CLEANING = "Cleaning and hygiene"
    FOOD = "Food and pantry"
    VEHICLES = "Fuel and vehicles"
    MAINTENANCE = "Tools and maintenance"
    PACKAGING = "Packaging"
    SAFETY = "Safety gear"
    OTHER = "Other"


# NCM is the Mercosur product code on every item, a tree read from left to right: chapter 48 is
# paper, 4819 inside it is boxes. The longest prefix wins.
_PREFIXES = {
    Category.OFFICE: "48 49 3215 3506 8214 8305 8472 9608 9609 9610",
    Category.IT: "8443 8471 8473 8504 8517 8518 8523 8525 8528 8544",
    Category.FURNITURE: "94",
    Category.CLEANING: "3401 3402 3808 4818 9603",
    Category.FOOD: "04 07 08 09 10 11 15 16 17 18 19 20 21 22",
    Category.VEHICLES: "2207 2710 2711 4011 8507 8708 8421",
    Category.MAINTENANCE: "3208 3209 3214 68 73 82 84 8481 8536 8539 9405",
    Category.PACKAGING: "3919 3920 3923 4819",
    Category.SAFETY: "4015 6116 6307 6401 6402 6403 6506 9004 9020",
}
_BY_PREFIX = {prefix: category for category, codes in _PREFIXES.items() for prefix in codes.split()}


def by_ncm(ncm: str) -> Category:
    return next((_BY_PREFIX[ncm[:n]] for n in (4, 2) if ncm[:n] in _BY_PREFIX), Category.OTHER)
