from django import template

register = template.Library()


@register.filter
def get_item(mapping, key):
    """Look up ``mapping[key]``, tolerating missing keys."""
    if mapping is None:
        return ""
    return mapping.get(key, "")


@register.filter
def url_without_page(querydict):
    """Serialize request.GET excluding the ``page`` key so paginated lists
    keep every active filter (search, action, …) while paging."""
    if querydict is None:
        return ""
    params = querydict.copy()
    params.pop("page", None)
    return params.urlencode()