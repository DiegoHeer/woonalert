from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS = 6371

Point = tuple[float, float]  # latitude, longitude


def kilometres(start: Point, end: Point) -> float:
    """The straight line over the ground, with the haversine formula."""
    (latitude, longitude), (other_latitude, other_longitude) = start, end
    north = sin(radians(other_latitude - latitude) / 2) ** 2
    east = sin(radians(other_longitude - longitude) / 2) ** 2
    return 2 * EARTH_RADIUS * asin(sqrt(north + cos(radians(latitude)) * cos(radians(other_latitude)) * east))
