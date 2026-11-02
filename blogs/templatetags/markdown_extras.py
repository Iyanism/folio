import markdown as md
from django import template
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter(name="markdown")
def markdown_filter(value):
    if not value:
        return ""
    html = md.markdown(
        value,
        extensions=[
            "fenced_code",   # ```code blocks```
            "tables",        # | a | b | tables
            "sane_lists",    # proper nested list handling
            "nl2br",         # single newline → <br> (editor uses plain textarea)
        ],
        output_format="html",
    )
    return mark_safe(html)