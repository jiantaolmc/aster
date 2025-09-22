# -*- coding: utf-8 -*-
"""
AsterDex 下单脚本（spot / future），打印返回体与频率限制信息。
依赖: requests
pip install requests
"""

import time
import hmac
import hashlib
import requests
from urllib.parse import urlencode

from fun.aster import ac2_key, ac2_se, c7_se, c7_key


def place_order(
    market: str,                 # "spot" 或 "future"
    api_key: str,
    api_secret: str,
    symbol: str,
    side: str,                   # "BUY" / "SELL"
    order_type: str,             # "LIMIT" / "MARKET" / ...
    quantity,                    # 字符串或数字，注意与交易对精度匹配
    price=None,                  # 限价单需要
    timeInForce=None,            # "GTC" / "IOC" / "FOK" / "GTX"
    recvWindow: int = 5000,      # 可按需调整
    newOrderRespType: str = None,# spot: ACK/RESULT/FULL; future: ACK/RESULT
    **extra                      # 透传额外参数（如 positionSide/reduceOnly 等）
):
    """
    只负责下单与打印频率限制相关信息。
    返回: requests.Response
    """
    if market.lower() == "spot":
        base_url = "https://sapi.asterdex.com"
        path = "/api/v1/order"
    elif market.lower() == "future":
        base_url = "https://fapi.asterdex.com"
        path = "/fapi/v1/order"
    else:
        raise ValueError("market 只能是 'spot' 或 'future'")

    # 组装参数（统一走 body，避免混用 query/body 时签名拼接差异）
    params = {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": quantity,
        "timestamp": int(time.time() * 1000),
    }
    if recvWindow is not None:
        params["recvWindow"] = recvWindow
    if price is not None:
        params["price"] = price
    if timeInForce is not None:
        params["timeInForce"] = timeInForce
    if newOrderRespType is not None:
        params["newOrderRespType"] = newOrderRespType
    if extra:
        params.update(extra)

    # 计算签名（HMAC-SHA256）
    payload = urlencode(params, doseq=True)
    signature = hmac.new(
        api_secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    payload_with_sig = f"{payload}&signature={signature}"

    headers = {
        "X-MBX-APIKEY": api_key,  # 文档规定的鉴权头
        "Content-Type": "application/x-www-form-urlencoded",
    }

    url = base_url + path
    try:
        resp = requests.post(url, headers=headers, data=payload_with_sig, timeout=15)
    except requests.RequestException as e:
        print(f"[HTTP ERROR] {e}")
        return None

    # 打印 HTTP 状态码与返回体
    print(f"[{market.upper()}] HTTP {resp.status_code}")
    try:
        print("[Body]", resp.json())
    except ValueError:
        print("[Body]", resp.text)

    # 打印频率限制相关响应头
    rate_headers = {}
    for k, v in resp.headers.items():
        ku = k.upper()
        if ku.startswith("X-MBX-USED-WEIGHT") or ku.startswith("X-MBX-ORDER-COUNT") or ku == "RETRY-AFTER":
            rate_headers[k] = v

    if rate_headers:
        print("[RateLimit-Headers]", rate_headers)
    else:
        print("[RateLimit-Headers] <none>")

    return resp


if __name__ == "__main__":
    # === 使用示例（请替换为你的 KEY/SECRET，并确认交易对/精度/风控） ===
    API_KEY = c7_key
    API_SECRET = c7_se

    # 现货限价单示例
    # 注：spot baseURL 与下单路由参见文档 https://sapi.asterdex.com /api/v1/order
    for i in range(10000):
        place_order(
            market="spot",
            api_key=API_KEY,
            api_secret=API_SECRET,
            symbol="ASTERUSDT",
            side="BUY",
            order_type="LIMIT",
            quantity="0.02",
            price="0",
            timeInForce="GTC",
            newOrderRespType="FULL"  # 需要更多成交细节可用 FULL（spot 支持）
        )

    # 合约限价单示例
    # 注：future baseURL 与下单路由参见文档 https://fapi.asterdex.com /fapi/v1/order
    # place_order(
    #     market="future",
    #     api_key=API_KEY,
    #     api_secret=API_SECRET,
    #     symbol="BTCUSDT",
    #     side="BUY",
    #     order_type="LIMIT",
    #     quantity="0.001",
    #     price="10000",
    #     timeInForce="GTC",
    #     newOrderRespType="RESULT"  # future 常用 ACK/RESULT
    #     # 亦可透传 positionSide="LONG"/"SHORT" 等参数
    # )


#  python3 -u /home/python/web_repository/aster.py
