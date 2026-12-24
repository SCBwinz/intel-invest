"""Worked examples: loan sums done here in code, so that a script can only say what the sum says. No bank or lender is named.

A flat rate charges interest on the whole loan for the whole time. A reducing rate charges it only on what is still owed. The same
monthly payment can therefore be said as a low flat rate or as a much higher reducing one.
"""


def rupees(n):
    """1,00,000 the way India writes it."""
    s = str(int(round(n))); head, tail = s[:-3], s[-3:]
    while len(head) > 2: head, tail = head[:-2], head[-2:] + ',' + tail
    return (head + ',' if head else '') + tail


def payment(loan, rate, months):
    """The equal monthly payment at a yearly rate charged on what is still owed."""
    r = rate / 1200
    return loan / months if not r else loan * r / (1 - (1 + r) ** -months)


def true_rate(loan, monthly, months):
    """The yearly rate on what is still owed that gives this monthly payment."""
    lo, hi = 0., 200.
    for _ in range(80):
        mid = (lo + hi) / 2
        if payment(loan, mid, months) < monthly: lo = mid
        else: hi = mid
    return (lo + hi) / 2


def flat_or_reducing(loan, rate, years):
    """What a loan costs at the same rate said both ways. All rupee figures are to the nearest rupee, the rate to one decimal."""
    months = int(years * 12); interest = loan * rate / 100 * years; flat = (loan + interest) / months; fair = payment(loan, rate, months)
    return {'flat_interest': round(interest), 'flat_monthly': round(flat), 'true_rate': round(true_rate(loan, flat, months), 1),
            'reducing_monthly': round(fair), 'reducing_interest': round(fair * months - loan), 'extra': round(interest) - round(fair * months - loan)}


def facts(asked, today):
    """Facts for {"loan": 100000, "rate": 10, "years": 3}: each is a sum anyone can repeat."""
    loan, rate, years = asked['loan'], asked['rate'], asked['years']
    if not (1000 <= loan <= 10**8 and 1 <= rate <= 40 and years in range(1, 31)): raise ValueError('that sum is outside what this page can work out')
    x = flat_or_reducing(loan, rate, years); what = f'a loan of {rupees(loan)} rupees for {years} years ({years * 12} monthly payments)'
    lines = [('sum_flat', f'At a {rate:g}% flat rate, {what} costs {rupees(x["flat_interest"])} rupees in interest and {rupees(x["flat_monthly"])} rupees a month',
              f'{rupees(loan)} x {rate:g}% x {years} years = {rupees(x["flat_interest"])}; ({rupees(loan)} + {rupees(x["flat_interest"])}) / {years * 12} = {rupees(x["flat_monthly"])}'),
             ('sum_reducing', f'At {rate:g}% on the amount still owed (a reducing rate), {what} costs {rupees(x["reducing_interest"])} rupees in interest and {rupees(x["reducing_monthly"])} rupees a month',
              f'Equal monthly payment on {rupees(loan)} at {rate:g}% a year for {years * 12} months = {rupees(x["reducing_monthly"])}; total interest {rupees(x["reducing_interest"])}'),
             ('sum_true', f'A {rate:g}% flat rate on {what} is the same as about {x["true_rate"]:g}% on the amount still owed',
              f'{rupees(x["flat_monthly"])} rupees a month for {years * 12} months repays {rupees(loan)} at {x["true_rate"]:g}% a year on the amount still owed; the flat rate said is {rate:g}%'),
             ('sum_extra', f'The flat rate costs {rupees(x["extra"])} rupees more in interest than the same rate on the amount still owed',
              f'{rupees(x["flat_interest"])} - {rupees(x["reducing_interest"])} = {rupees(x["extra"])}')]
    return [{'ref': ref, 'claim': claim, 'quote': quote, 'publisher': 'Worked example', 'url': '', 'date': today.isoformat(), 'official': False, 'around': '', 'fresh': True, 'sum': True}
            for ref, claim, quote in lines]
