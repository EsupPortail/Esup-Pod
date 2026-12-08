"""
Esup-Pod - Test utilities.
"""


def results(response):
    """Return the list of results from a possibly paginated API response."""
    data = response.data
    return data.get("results", data) if isinstance(data, dict) else data
