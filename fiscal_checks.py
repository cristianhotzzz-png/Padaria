"""Targeted consistency checks for retail sales; not comprehensive fiscal validation."""
def cest_issue(ncm,cest):
    if cest=='1705100' and ncm!='19052090':
        return 'CEST 17.051.00 corresponde ao NCM 1905.20.90 (bolo de forma); conferir o par informado.'
    if cest.startswith('28'):
        return 'CEST do segmento 28 (venda porta a porta); confirmar código aplicável à venda de balcão.'
    if cest=='1711100' and ncm!='22021000':
        return 'CEST 17.111.00 corresponde ao NCM 2202.10.00; conferir classificação.'
    return ''
