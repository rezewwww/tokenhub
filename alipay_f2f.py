"""
支付宝当面付（F2F）模块
使用 alipay.trade.precreate 接口生成付款二维码
依赖: cryptography（已存在）, requests（已存在）
"""
import json
import time
import logging
from typing import Optional
from urllib.parse import urlencode

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.backends import default_backend
import base64

logger = logging.getLogger(__name__)

ALIPAY_GATEWAY = "https://openapi.alipay.com/gateway.do"
ALIPAY_SANDBOX_GATEWAY = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"


def _load_private_key(pem_str: str):
    """加载 PKCS8 格式的 RSA 私钥"""
    try:
        key = serialization.load_pem_private_key(
            pem_str.encode("utf-8") if "-----BEGIN" in pem_str else 
            f"-----BEGIN RSA PRIVATE KEY-----\n{pem_str}\n-----END RSA PRIVATE KEY-----".encode(),
            password=None,
            backend=default_backend()
        )
        return key
    except Exception as e:
        logger.error(f"加载支付宝私钥失败: {e}")
        return None


def _load_public_key(pem_str: str):
    """加载支付宝公钥"""
    try:
        key = serialization.load_pem_public_key(
            pem_str.encode("utf-8") if "-----BEGIN" in pem_str else 
            f"-----BEGIN PUBLIC KEY-----\n{pem_str}\n-----END PUBLIC KEY-----".encode(),
            backend=default_backend()
        )
        return key
    except Exception:
        return None


def _sign_string(params: dict, private_key_pem: str) -> str:
    """使用 RSA2 (SHA256withRSA) 对参数签名"""
    # 按 key 排序，拼接成 key=value&key=value
    sorted_keys = sorted(params.keys())
    sign_str = "&".join(f"{k}={params[k]}" for k in sorted_keys if params[k] != "" and params[k] is not None)
    
    key = _load_private_key(private_key_pem)
    if not key:
        raise ValueError("私钥格式错误")
    
    signature = key.sign(
        sign_str.encode("utf-8"),
        padding.PKCS1v15(),
        hashes.SHA256()
    )
    return base64.b64encode(signature).decode("utf-8")


def _verify_sign(params: dict, public_key_pem: str) -> bool:
    """验证支付宝回调签名"""
    signature = params.pop("sign", "")
    sign_type = params.pop("sign_type", "")
    
    sorted_keys = sorted(params.keys())
    sign_str = "&".join(f"{k}={params[k]}" for k in sorted_keys if params[k] != "" and params[k] is not None)
    
    key = _load_public_key(public_key_pem)
    if not key:
        return False
    
    try:
        key.verify(
            base64.b64decode(signature),
            sign_str.encode("utf-8"),
            padding.PKCS1v15(),
            hashes.SHA256()
        )
        return True
    except Exception:
        return False


def create_qr_pay(
    app_id: str,
    private_key: str,
    order_no: str,
    amount: int,  # 单位：分
    subject: str = "TokenHub 充值",
    notify_url: str = "",
    sandbox: bool = False
) -> dict:
    """
    创建支付宝当面付二维码
    返回: {"success": True, "qr_code": "https://..."} 或 {"success": False, "error": "..."}
    """
    # 金额转为元（支付宝用元为单位）
    amount_yuan = f"{amount / 100:.2f}"
    
    # 构建请求参数
    biz_content = {
        "out_trade_no": order_no,
        "total_amount": amount_yuan,
        "subject": subject,
        "timeout_express": "5m",  # 5分钟有效
    }
    
    params = {
        "app_id": app_id,
        "method": "alipay.trade.precreate",
        "format": "JSON",
        "charset": "utf-8",
        "sign_type": "RSA2",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        "version": "1.0",
        "biz_content": json.dumps(biz_content, ensure_ascii=False),
    }
    
    if notify_url:
        params["notify_url"] = notify_url
    
    # 签名
    try:
        params["sign"] = _sign_string(params, private_key)
    except Exception as e:
        return {"success": False, "error": f"签名失败: {e}"}
    
    # 发送请求
    gateway = ALIPAY_SANDBOX_GATEWAY if sandbox else ALIPAY_GATEWAY
    try:
        resp = requests.post(gateway, data=params, timeout=10)
        resp.encoding = "utf-8"
        result = resp.json()
        
        response = result.get("alipay_trade_precreate_response", {})
        sign = result.get("sign", "")
        
        if response.get("code") == "10000":
            return {
                "success": True,
                "qr_code": response.get("qr_code", ""),
                "out_trade_no": response.get("out_trade_no", order_no),
            }
        else:
            error_msg = response.get("sub_msg", response.get("msg", "未知错误"))
            sub_code = response.get("sub_code", "")
            return {"success": False, "error": f"[{sub_code}] {error_msg}"}
            
    except requests.exceptions.Timeout:
        return {"success": False, "error": "请求支付宝超时，请重试"}
    except requests.exceptions.ConnectionError:
        return {"success": False, "error": "无法连接到支付宝服务器，请检查网络"}
    except json.JSONDecodeError:
        return {"success": False, "error": "支付宝返回数据格式异常"}
    except Exception as e:
        return {"success": False, "error": f"请求支付宝失败: {e}"}


def verify_notify(data: dict, alipay_public_key: str) -> bool:
    """验证支付宝异步通知的签名"""
    if not data:
        return False
    
    # 只验证 notify_type = trade_status_sync 的请求
    if data.get("notify_type") != "trade_status_sync":
        return False
    
    # 只验证交易成功的通知
    trade_status = data.get("trade_status", "")
    if trade_status != "TRADE_SUCCESS":
        return False
    
    return _verify_sign(dict(data), alipay_public_key)


def check_order_status(
    app_id: str,
    private_key: str,
    order_no: str,
    sandbox: bool = False
) -> dict:
    """
    主动查询订单状态
    返回: {"success": True, "trade_status": "WAIT_BUYER_PAY"|"TRADE_SUCCESS"|"TRADE_CLOSED", ...}
    """
    biz_content = {
        "out_trade_no": order_no,
    }
    
    params = {
        "app_id": app_id,
        "method": "alipay.trade.query",
        "format": "JSON",
        "charset": "utf-8",
        "sign_type": "RSA2",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        "version": "1.0",
        "biz_content": json.dumps(biz_content, ensure_ascii=False),
    }
    
    try:
        params["sign"] = _sign_string(params, private_key)
    except Exception as e:
        return {"success": False, "error": f"签名失败: {e}"}
    
    gateway = ALIPAY_SANDBOX_GATEWAY if sandbox else ALIPAY_GATEWAY
    try:
        resp = requests.post(gateway, data=params, timeout=10)
        resp.encoding = "utf-8"
        result = resp.json()
        
        response = result.get("alipay_trade_query_response", {})
        if response.get("code") == "10000":
            return {
                "success": True,
                "trade_status": response.get("trade_status", ""),
                "out_trade_no": response.get("out_trade_no", ""),
                "total_amount": response.get("total_amount", "0"),
                "send_pay_date": response.get("send_pay_date", ""),
            }
        else:
            return {"success": False, "error": response.get("sub_msg", "查询失败")}
    except Exception as e:
        return {"success": False, "error": str(e)}
