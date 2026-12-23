from .cart import SESSION_KEY


def cart_summary(request):
    """Cheap badge count straight from the session — no database hit."""
    data = request.session.get(SESSION_KEY, {}) if hasattr(request, "session") else {}
    return {"cart_count": sum(int(q) for q in data.values())}
