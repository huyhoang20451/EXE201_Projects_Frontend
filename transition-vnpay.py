from flask import Flask, request, jsonify, redirect
from datetime import datetime
import hashlib
import hmac
import urllib.parse

app = Flask(__name__)

# Config VNPAY
VNPAY_TMN_CODE = "FEJUIRPO"
VNPAY_HASH_SECRET_KEY = "OQS4K5WVO7RJ67NK4SCVTFB2BI59Z9EX"
VNPAY_PAYMENT_URL = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"
VNPAY_RETURN_URL = "http://localhost:5000/payment_return"


def hmacsha512(key, data):
    return hmac.new(key.encode(), data.encode(), hashlib.sha512).hexdigest()


@app.route("/create_payment", methods=["POST"])
def create_payment():
    # Accept JSON or form-encoded submissions
    if request.is_json:
        data = request.get_json()
    else:
        # support application/x-www-form-urlencoded or multipart/form-data
        data = request.form.to_dict()

    order_id = data.get("order_id")
    amount_raw = data.get("amount")
    order_desc = data.get("order_desc", "Thanh toan don hang")
    order_type = data.get("order_type", "other")
    bank_code = data.get("bank_code", "")

    # Validate amount
    try:
        amount_val = int(amount_raw)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid amount. Send numeric 'amount' in VND (e.g. 10000)."}), 400

    # VNPay expects amount in smallest unit (VND * 100)
    amount = amount_val * 100

    # If no order_id provided, generate one
    if not order_id:
        order_id = datetime.now().strftime("%Y%m%d%H%M%S")

    vnp_params = {
        "vnp_Version": "2.1.0",
        "vnp_Command": "pay",
        "vnp_TmnCode": VNPAY_TMN_CODE,
        "vnp_Amount": amount,
        "vnp_CurrCode": "VND",
        "vnp_TxnRef": order_id,
        "vnp_OrderInfo": order_desc,
        "vnp_OrderType": order_type,
        "vnp_Locale": "vn",
        "vnp_ReturnUrl": VNPAY_RETURN_URL,
        "vnp_IpAddr": request.remote_addr,
        "vnp_CreateDate": datetime.now().strftime("%Y%m%d%H%M%S"),
    }

    if bank_code:
        vnp_params["vnp_BankCode"] = bank_code

    # Sort params để tạo chuỗi query
    sorted_params = sorted(vnp_params.items())
    query_string = urllib.parse.urlencode(sorted_params)

    # Tạo chữ ký SHA512
    # Use URL-encoded values (quote_plus) when building the hash input to match VNPay's expectations
    sign_parts = []
    for k, v in sorted_params:
        sign_parts.append(f"{k}={urllib.parse.quote_plus(str(v))}")
    sign_data = "&".join(sign_parts)
    vnp_secure_hash = hmacsha512(VNPAY_HASH_SECRET_KEY, sign_data)

    # Build URL
    payment_url = f"{VNPAY_PAYMENT_URL}?{query_string}&vnp_SecureHash={vnp_secure_hash}"

    # Redirect the client to VNPay payment page (sandbox)
    return redirect(payment_url)


@app.route("/payment_return")
def payment_return():
    vnp_data = request.args.to_dict()
    vnp_secure_hash = vnp_data.pop("vnp_SecureHash", None)

    # Tạo chuỗi hash để verify
    # VNPay signs only parameters that start with 'vnp_'. Use quote_plus on values.
    filtered = {k: v for k, v in vnp_data.items() if str(k).startswith('vnp_')}
    sorted_params = sorted(filtered.items())
    sign_parts = [f"{k}={urllib.parse.quote_plus(str(v))}" for k, v in sorted_params]
    sign_data = "&".join(sign_parts)
    check_hash = hmacsha512(VNPAY_HASH_SECRET_KEY, sign_data)

    if check_hash == vnp_secure_hash:
        return jsonify({"status": "success", "data": vnp_data})
    else:
        return jsonify({"status": "failed", "message": "Invalid signature"})


if __name__ == "__main__":
    app.run(port=5000, debug=True)