def nearest_lakh(value):
    try:
        v = float(value)
    except:
        v = 0.0
    return int(round(v/100000.0)*100000)

def calculate_emi(P, annual_rate_percent, n_months):
    if n_months == 0:
        return 0.0
    r = annual_rate_percent/100.0/12.0
    P = float(P)
    if r == 0:
        return P / n_months
    emi = P * r * (1+r)**n_months / ((1+r)**n_months - 1)
    return emi
