import os
import akshare as ak
import requests
from datetime import datetime
from config import (
    DEEPSEEK_API_KEY, WECHAT_WEBHOOK,
    STOCK_LIST, FUTURE_LIST,
    LANGUAGE, REPORT_LENGTH
)

# -------------------- 1. 获取A股数据 --------------------
def get_stock_data(stock_code):
    """获取单只A股/指数的最新数据"""
    try:
        # 区分个股和指数
        if stock_code.startswith(("00", "30", "60", "90")):
            df = ak.stock_zh_a_daily(symbol=stock_code, adjust="qfq").tail(1)
            name = ak.stock_info_a_code_name(code=stock_code)
        else:
            df = ak.stock_zh_index_daily(symbol=stock_code).tail(1)
            name = stock_code
        
        if df.empty:
            return f"{stock_code}：数据获取失败"
        
        latest = df.iloc[-1]
        return f"{name}({stock_code})：收盘价{latest['收盘']:.2f}，涨跌幅{latest['涨跌幅']:.2f}%"
    except Exception as e:
        return f"{stock_code}：{str(e)[:20]}"

# -------------------- 2. 获取期货数据 --------------------
def get_future_data(future_code):
    """获取单只期货合约的最新数据"""
    try:
        df = ak.futures_zh_daily(symbol=future_code, adjust="0").tail(1)
        if df.empty:
            return f"{future_code}：数据获取失败"
        
        latest = df.iloc[-1]
        return f"{future_code}：收盘价{latest['收盘']:.2f}，涨跌幅{latest['涨跌幅']:.2f}%，持仓量{latest['持仓量']}"
    except Exception as e:
        return f"{future_code}：{str(e)[:20]}"

# -------------------- 3. DeepSeek AI生成分析报告 --------------------
def generate_ai_report(stock_data, future_data):
    """调用DeepSeek API生成分析报告"""
    if not DEEPSEEK_API_KEY:
        return "未配置DeepSeek API Key，无法生成AI分析"
    
    # 构造专业分析提示词
    prompt = f"""
    你是拥有10年A股和期货分析经验的资深分析师，严格按以下要求生成报告：
    1. 语言：{LANGUAGE}，篇幅：{REPORT_LENGTH}（short=100字内，medium=200字，long=300字）；
    2. 内容：先总结当日核心数据，再分析涨跌关键因素，最后给出简洁操作建议；
    3. 风格：专业且通俗，不使用晦涩术语，建议仅供参考，不构成投资建议；
    4. 格式：分A股、期货、总结三部分，换行清晰。

    A股数据：
    {stock_data}

    期货数据：
    {future_data}
    """

    # DeepSeek API调用核心
    url = "https://api.deepseek.com/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
    }
    payload = {
        "model": "deepseek-chat",  # 免费版可用模型
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,        # 随机性：0严谨/1灵活
        "max_tokens": 500          # 最大生成字符数
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        response.raise_for_status()  # 捕获HTTP错误
        result = response.json()
        return result["choices"][0]["message"]["content"]
    except Exception as e:
        return f"AI分析生成失败：{str(e)[:50]}"

# -------------------- 4. 企业微信推送 --------------------
def send_wechat(msg):
    """将报告推送到企业微信（同步到普通微信）"""
    if not WECHAT_WEBHOOK:
        print("未配置企业微信Webhook，跳过推送")
        return
    
    headers = {"Content-Type": "application/json"}
    data = {
        "msgtype": "text",
        "text": {"content": msg}
    }

    try:
        res = requests.post(WECHAT_WEBHOOK, json=data, headers=headers)
        res.raise_for_status()
        if res.json()["errcode"] == 0:
            print("? 微信推送成功")
        else:
            print(f"? 微信推送失败：{res.text}")
    except Exception as e:
        print(f"? 微信推送异常：{str(e)}")

# -------------------- 5. 主执行逻辑 --------------------
if __name__ == "__main__":
    print("===== 开始获取A股数据 =====")
    # 处理A股列表
    stock_list = [code.strip() for code in STOCK_LIST.split(",")]
    stock_data = [get_stock_data(code) for code in stock_list]
    stock_text = "\n".join(stock_data)

    print("===== 开始获取期货数据 =====")
    # 处理期货列表
    future_list = [code.strip() for code in FUTURE_LIST.split(",")]
    future_data = [get_future_data(code) for code in future_list]
    future_text = "\n".join(future_data)

    print("===== AI生成分析报告 =====")
    # 生成AI分析报告
    ai_report = generate_ai_report(stock_text, future_text)
    # 拼接最终报告
    final_report = f"""
【每日A股+期货分析报告 {datetime.now().strftime('%Y-%m-%d %H:%M')}】
{ai_report}

===== 原始数据 =====
A股：
{stock_text}

期货：
{future_text}

??  提示：以上分析仅供参考，不构成任何投资建议
    """
    print(final_report)

    print("===== 推送分析报告 =====")
    # 推送到微信
    send_wechat(final_report)
    print("===== 执行完成 =====")