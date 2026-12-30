import os

import json
from urllib import response

from flask import Flask, jsonify, render_template, request, current_app, stream_with_context,Response
import requests
from dotenv import load_dotenv
from db import insert_message


app = Flask(__name__)

# 从项目根目录 .env 加载环境变量
load_dotenv()

# 读取 DeepSeek API Key；拿不到时稍后返回友好错误
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")

# 在启动日志里只提示是否配置，绝不打印 Key 本身
print("DeepSeek API Key 已配置" if DEEPSEEK_API_KEY else "未检测到 DEEPSEEK_API_KEY")

def call_deepseek(question):
    """
    调用 DeepSeek 非流式接口。
    返回 (answer, error_status_code, error_msg)
    成功：answer 为字符串，error_status_code=None
    失败：answer="", error_status_code=HTTP状态码, error_msg=友好说明
    """
    api_key = DEEPSEEK_API_KEY
    if not api_key:
        return "", 500, "后端未配置 DEEPSEEK_API_KEY，请检查 .env"

    url = "https://api.deepseek.com/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "user", "content": question}
        ],
        "stream": False
    }

    try:
        # 非流式请求；timeout 防止后端无限卡住
        res = requests.post(url, headers=headers, json=payload, timeout=30)

        # 状态码处理：401 Key 错；429 限流；5xx 对方服务问题
        if res.status_code == 401:
            return "", 401, "DeepSeek API Key 无效或未授权（401）"
        if res.status_code == 404:
            return "", 404, "DeepSeek 接口地址错误（404）"
        if res.status_code == 429:
            return "", 429, "请求过于频繁，触发限流（429），请稍后重试"
        if res.status_code >= 500:
            return "", res.status_code, f"DeepSeek 服务暂时异常（{res.status_code}），请稍后重试"
        if res.status_code != 200:
            # 其他 4xx：把简短错误内容返回，便于课堂排错
            return "", res.status_code, f"DeepSeek 调用失败（{res.status_code}）：{res.text[:200]}"

        data = res.json()

        # 解析返回结构：choices[0].message.content
        try:
            answer = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            return "", 500, "DeepSeek 返回结构异常，无法解析 choices[0].message.content"

        return answer, None, ""

    except requests.exceptions.Timeout:
        return "", 504, "调用 DeepSeek 超时（Timeout），请稍后重试"
    except requests.exceptions.RequestException as e:
        return "", 502, f"调用 DeepSeek 网络异常：{e}"
    except Exception as e:
        return "", 500, f"后端调用 DeepSeek 未知异常：{e}"

@app.get("/")
def index():
    return render_template("index2.html")


@app.get("/api/ping")
def ping():
    return jsonify({"code": 200, "msg": "pong"})


@app.get("/api/hello")
def hello():
    return jsonify({"code": 200, "msg": "hello backend", "from": "flask"})


# 1. GET 查询参数
@app.get("/api/greet")
def greet():
    name = request.args.get("name", "同学")
    return jsonify({"code": 200, "msg": f"你好，{name}"})


# 2. 路径参数
@app.get("/api/echo/<name>")
def echo(name):
    return jsonify({"code": 200, "hello": name})


@app.get("/api/student/<int:student_id>")
def student_detail(student_id):
    return jsonify({"code": 200, "student_id": student_id, "name": "模拟学生"})


# 3. POST JSON（AI 聊天主线）
@app.post("/api/chat")
def chat():
    # 1. 解析并校验 JSON 请求体
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "code": 400,
            "msg": "请求体必须是合法 JSON 对象",
            "answer": ""
        }), 400

    question = data.get("question", "")
    if not isinstance(question, str) or not question.strip():
        return jsonify({
            "code": 400,
            "msg": "question 不能为空",
            "answer": ""
        }), 400

    question = question.strip()

    # 前端未传 session_id 的情况，就给个默认值 default
    session_id = data.get("session_id","default")

    # 2. 先写 user 消息；数据库失败只记录警告，不阻断聊天
    user_id = insert_message(session_id, "user", question)
    if user_id is None:
        print("[DB 警告] user 消息入库失败，聊天继续")

    # 3. 调 DeepSeek 非流式
    answer, err_status, err_msg = call_deepseek(question)

    # 4. 模型失败：记录日志、返回错误，不写 assistant
    if err_status is not None:
        print(f"[DeepSeek 错误] status={err_status}, msg={err_msg}")
        return jsonify({
            "code": err_status,
            "msg": err_msg,
            "answer": ""
        }), err_status

    # 5. 模型成功：写 assistant；数据库失败只记录警告
    assistant_id = insert_message(session_id, "assistant", answer)
    if assistant_id is None:
        print("[DB 警告] assistant 消息入库失败")

    # 6. 返回真实回答给前端
    return jsonify({
        "code": 200,
        "answer": answer
    }), 200

# 4. POST 表单 application/x-www-form-urlencoded
@app.post("/api/form-demo")
def form_demo():
    name = request.form.get("name", "")
    age = request.form.get("age", "")

    if not name.strip():
        return jsonify({"code": 400, "msg": "name 不能为空"}), 400

    return jsonify({"code": 200, "name": name, "age": age, "msg": "收到 form 表单"})


# 5. POST multipart/form-data 文件上传
@app.post("/api/upload-demo")
def upload_demo():
    note = request.form.get("note", "")
    file = request.files.get("file")

    if file is None or file.filename == "":
        return jsonify({"code": 400, "msg": "请上传文件，字段名 file"}), 400

    upload_dir = os.path.join(current_app.root_path, "static", "img", "uploads")
    os.makedirs(upload_dir, exist_ok=True)

    safe_name = os.path.basename(file.filename)
    save_path = os.path.join(upload_dir, safe_name)
    file.save(save_path)

    return jsonify({
        "code": 200,
        "msg": "上传成功",
        "filename": safe_name,
        "note": note,
        "url": f"/static/img/uploads/{safe_name}"
    })


# 注册一个POST类型的路由，接口路径为 /api/chat/stream，用于处理流式聊天请求
# 注册一个POST类型的路由，接口路径为 /api/chat/stream，用于处理流式聊天请求
@app.post("/api/chat/stream")
def chat_stream():
    # -------------------------- 第一部分：路由层参数校验 --------------------------
    # 1. 路由内校验参数
    # 从请求中获取JSON格式的请求体，silent=True表示解析失败时不抛出异常，直接返回None
    data = request.get_json(silent=True)

    # 校验请求体是否为合法的字典类型，避免后续逻辑出现类型错误
    if not isinstance(data, dict):
        return jsonify({
            "code": 400,
            "msg": "请求体必须是合法 JSON 对象",
            "answer": ""
        }), 400

    # 从请求体中取出question字段，未传递时默认返回空字符串
    question = data.get("question", "")

    # 校验question字段必须是字符串类型，且非空、非纯空白字符
    if not isinstance(question, str) or not question.strip():
        return jsonify({
            "code": 400,
            "msg": "question 不能为空",
            "answer": ""
        }), 400

    # 对question字符串做首尾空白字符的清洗，避免多余空格影响大模型效果
    question = question.strip()
    # 从请求体中取出session_id字段，未传递时使用"default"作为默认会话标识
    session_id = data.get("session_id", "default")

    # 从全局配置/环境变量中获取DeepSeek平台的API密钥
    api_key = os.getenv("DEEPSEEK_API_KEY")

    # 校验API密钥是否存在，不存在时返回500错误提示后端配置缺失
    if not api_key:
        return jsonify({
            "code": 500,
            "msg": "后端未配置 DEEPSEEK_API_KEY，请检查 .env",
            "answer": ""
        }), 500

    # -------------------------- 第二部分：写入用户侧消息 --------------------------
    # 2. 流开始前写 user（短连接，写完即关）
    # 将用户输入的问题写入数据库，标记消息角色为user，关联当前会话session_id
    user_id = insert_message(session_id, "user", question)

    # 写入失败时不阻断主流程，仅打印警告日志，保证流式聊天可以正常继续
    if user_id is None:
        print("[DB 警告] user 消息入库失败，流式继续")

    # 定义DeepSeek官方接口的请求地址
    url = "https://api.deepseek.com/chat/completions"

    # 构造请求头，包含鉴权用的Authorization字段和声明请求体格式的Content-Type
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    # 构造发给DeepSeek接口的请求体参数
    payload = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": question}],
        "stream": True  # 必须开启流式
    }

    # -------------------------- 第三部分：定义流式生成器函数 --------------------------
    # 3. 生成器：每次 yield 一块 SSE
    def generate():
        # 定义变量完整记录大模型返回的全部内容，用于后续写入数据库
        full_answer = ""

        # 定义接口响应对象变量，初始设为空，后续用于控制连接关闭
        res = None

        try:
            # 向DeepSeek接口发起POST请求，开启stream=True启用流式响应读取
            # 设置60秒超时，避免请求长时间无响应卡住
            res = requests.post(
                url,
                headers=headers,
                json=payload,
                stream=True,
                timeout=60
            )

            # 校验接口返回状态码，非200表示接口调用异常
            if res.status_code != 200:
                msg = f"DeepSeek 调用失败（{res.status_code}）：{res.text[:200]}"
                print(f"[DeepSeek 错误] {msg}")
                # 向前端返回携带错误信息的SSE数据块
                yield f"data: {json.dumps({'error': msg}, ensure_ascii=False)}\n\n"
                # 发送SSE标准结束标记，告知前端流已终止
                yield "data: [DONE]\n\n"
                return  # 直接退出生成器，终止后续逻辑

            # 按行遍历接口返回的SSE数据流
            for line in res.iter_lines():
                if not line:
                    continue

                # 将字节类型的行内容解码为UTF-8字符串
                decoded = line.decode("utf-8")

                # 只处理以"data: "开头的SSE标准行，跳过其他格式的无效行
                if not decoded.startswith("data: "):
                    continue

                # 截取"data: "前缀之后的实际内容，去除首尾空白字符
                data_str = decoded[6:].strip()

                # 遇到SSE标准结束标记[DONE]，跳出循环终止流的读取
                if data_str == "[DONE]":
                    break

                try:
                    # 将截取到的字符串->字典
                    chunk = json.loads(data_str)
                    # 从响应体中取出delta字段，也就是本次增量返回的内容块
                    delta = chunk["choices"][0].get("delta", {})
                    # 从delta中提取本次返回的文本内容，无内容时返回空字符串
                    content = delta.get("content", "")

                    # 捕获JSON解析错误、字段不存在、索引越界等异常，打印警告后跳过当前无效行
                    # 不知道也没关系，统一换成 Exception as e
                except Exception as e:
                    print(f"[SSE 解析警告] 跳过异常块: {e}")
                    continue

                if content:
                    full_answer += content
                    # 每个增量 yield 一块 SSE，注意双换行
                    # 将增量内容序列化为JSON，按照SSE格式yield返回给前端
                    # 末尾的双换行是SSE协议的强制要求，用于标记单条消息结束
                    yield f"data: {json.dumps({'content': content}, ensure_ascii=False)}\n\n"

            # 流正常结束：写完整 assistant（短连接）
            if full_answer:
                assistant_id = insert_message(session_id, "assistant", full_answer)
                if assistant_id is None:
                    print("[DB 警告] assistant 消息入库失败")
            else:
                print("[SSE 警告] full_answer 为空，不写 assistant")

            # 流全部内容返回完成后，发送最终的SSE结束标记
            yield "data: [DONE]\n\n"


        except Exception as e:
            print(f"[SSE 错误] 生成器异常：{e}")
            # 向前端返回服务端异常的错误信息
            yield f"data: {json.dumps({'error': f'服务端流式异常：{e}'}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        finally:
            # 确保上游连接被关闭
            if res is not None:
                res.close()

    # -------------------------- 第四部分：返回SSE流式响应 --------------------------
    # 4. 返回 SSE 响应
    # 使用stream_with_context包裹生成器，保证在Flask上下文内安全执行生成器逻辑
    # 指定mimetype为text/event-stream，标识这是一个SSE协议的流式响应
    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream"
    )
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)