"""Value object para URL de Amazon — preservado del script original."""


def amazon_url(title: str) -> str:
    """Genera URL de búsqueda en Amazon México para el título dado."""
    if not title:
        return "NA"
    return f"https://www.amazon.com.mx/s?k={title.replace(' ', '+')}"
