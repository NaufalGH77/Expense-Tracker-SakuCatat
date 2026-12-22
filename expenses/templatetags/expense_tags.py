from django import template
from expenses.i18n import (
    PAYMENT_LABELS,
    format_date_long,
    format_idr,
    format_month_year,
)

register = template.Library()


@register.filter(name='idr')
def idr_filter(value):
    return format_idr(value, signed=False)


@register.filter(name='idr_outflow')
def idr_outflow_filter(value):
    return format_idr(value, signed=True, sign_char='-')


@register.filter(name='idr_inflow')
def idr_inflow_filter(value):
    return format_idr(value, signed=True, sign_char='+')


@register.filter(name='idr_tx')
def idr_tx_filter(value, tx_type):
    sign_char = '+' if tx_type == 'income' else '-'
    return format_idr(value, signed=True, sign_char=sign_char)


@register.filter(name='cat_name')
def cat_name_filter(category, lang='id'):
    if not category:
        return ''
    return category.display_name(lang)


@register.filter(name='payment_label')
def payment_label_filter(method_code, lang='id'):
    labels = PAYMENT_LABELS.get(lang, PAYMENT_LABELS['id'])
    return labels.get(method_code, method_code)


@register.filter(name='date_group_label')
def date_group_label_filter(date_obj, lang='id'):
    return format_date_long(date_obj, lang)


@register.filter(name='month_label')
def month_label_filter(date_obj, lang='id'):
    return format_month_year(date_obj, lang)


@register.filter(name='soft_bg')
def soft_bg_filter(hex_color):
    """Convert #RRGGBB into a soft 12% alpha hex (#RRGGBB1F) for icon badges."""
    if isinstance(hex_color, str) and hex_color.startswith('#') and len(hex_color) == 7:
        return f'{hex_color}1A'
    return '#7C5CFC1A'
