"""Example symbols. Override in local.json, excluded from source control."""
import json
import re
from pathlib import Path

config = Path(__file__).with_name("local.json")
rules = json.loads(config.read_text()) if config.exists() else {
    "AAPL": ["MACD", "RSI", "MA20-50"],
    "MSFT": ["BB", "BREAK", "MA5-20", "MA50-200"],
}
allowed = {"MACD","RSI","BB","BREAK","MA5-20","MA20-50","MA50-200"}
if not rules or any(not re.fullmatch(r"[A-Z]{1,6}(?:\.L)?", k) or
                    not isinstance(v,list) or not v or not set(v)<=allowed
                    for k,v in rules.items()):
    raise ValueError("Invalid symbol or rule in local.json")
