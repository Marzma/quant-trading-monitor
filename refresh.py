"""Refresh public stock and currency data."""
from watch import Path, requests, save, main, sys

if __name__ == "__main__":
    Path("daily").mkdir(exist_ok=True)
    r=requests.get("https://query1.finance.yahoo.com/v8/finance/chart/GBPUSD=X?range=5y&interval=1d",
                   headers={"User-Agent":"Mozilla/5.0"},timeout=20)
    r.raise_for_status()
    if r.json()["chart"]["result"][0]["meta"]["symbol"]!="GBPUSD=X":
        raise ValueError("Unexpected currency data")
    save("daily/GBPUSD=X.json",r.content)
    import watch
    watch.online=True
    main()
