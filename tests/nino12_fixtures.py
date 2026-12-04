from datetime import date, timedelta


def archive(end_month):
    month = date(1982, 1, 1)
    rows = ["YR MON NINO1+2 ANOM NINO3 ANOM NINO4 ANOM NINO3.4 ANOM"]
    while month <= end_month:
        anomaly = "2.30" if month == end_month else "1.20"
        rows.append(f"{month.year} {month.month} 24.90 {anomaly} 25.00 0.20 26.00 0.10 25.00 0.20")
        month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
    return ("\n".join(rows) + "\n").encode("ascii")
