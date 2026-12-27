from django import template

register = template.Library()


@register.filter
def tag_list(value):
    return [tag.strip() for tag in value.split(",") if tag.strip()]
