# prices are shown in the daily report


def daily_total(amounts):
    return sum(amounts)


def report_line(day, total):
    return f"{day}: price total {total}"
