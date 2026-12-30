// =========================================================
// AI 客服聊天页 - 第8节：fetch 读取 SSE 流，真实打字机
// =========================================================

// 1. 获取页面元素（id 必须与 templates/index.html 一致）
const chatForm = document.getElementById("chat-form");
const msgInput = document.getElementById("msg-input");
const chatBox = document.getElementById("chat-box");
const sendBtn = document.getElementById("send-btn");
const stopBtn = document.getElementById("stop-btn");
const clearBtn = document.getElementById("clear-btn");

let currentController = null; // 当前正在生成的请求的刹车
// 2. 追加系统提示
function appendSystemMessage(text, isError = false) {
  const p = document.createElement("p");
  p.className = isError ? "sys-msg error" : "sys-msg";
  p.textContent = text;
  chatBox.appendChild(p);
  chatBox.scrollTop = chatBox.scrollHeight;
}

// 3. 创建 AI 消息骨架
// 返回正文 <p>，供 SSE 增量逐字追加
function createAiMessage() {
  const aiMsg = document.createElement("div");
  aiMsg.className = "ai-msg";

  const avatar = document.createElement("img");
  avatar.className = "avatar";
  avatar.src = "/static/img/uploads/pic.jpg"; // Flask static 路径
  avatar.alt = "AI 客服头像";

  const bubble = document.createElement("div");
  bubble.className = "bubble";

  const title = document.createElement("h3");
  title.textContent = "AI 客服";

  const content = document.createElement("p");

  const time = document.createElement("span");
  time.className = "time";
  time.textContent = "刚刚";

  bubble.appendChild(title);
  bubble.appendChild(content);
  bubble.appendChild(time);

  aiMsg.appendChild(avatar);
  aiMsg.appendChild(bubble);

  chatBox.appendChild(aiMsg);
  chatBox.scrollTop = chatBox.scrollHeight;

  return content;
}

// 4. 读取 SSE 流
// 使用 async/await + while，处理半包/粘包、TextDecoder 中文跨块
async function readSSE(response) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");

  let buffer = "";          // 行缓冲：处理半包/粘包
  let aiContentEl = null;   // AI 气泡正文 <p>
  let finished = false;     // 是否收到 [DONE] 或错误结束

  try {
    while (!finished) {
      const { value, done } = await reader.read();

      if (done) {
        // 流结束，flush 解码器剩余字节
        buffer += decoder.decode();
      } else {
        // stream:true：不完整多字节字符先保留，等下一块拼
        buffer += decoder.decode(value, { stream: true });
      }

      // 按换行拆；最后一段可能是半包，留回 buffer
      const lines = buffer.split(/\r?\n/);
      buffer = lines.pop() || "";

      for (const rawLine of lines) {
        const line = rawLine.trim();

        // SSE 空行/注释/非 data 行忽略
        if (!line) continue;
        if (!line.startsWith("data:")) continue;

        // 去掉 "data:" 前缀
        const dataStr = line.slice(5).trim();

        // [DONE] 不是 JSON，先判断
        if (dataStr === "[DONE]") {
          finished = true;
          break;
        }

                try {
                    const data = JSON.parse(dataStr);

                    // 后端流内错误事件
                    if (data.error) {
                        appendSystemMessage("❌ " + data.error, true);
                        finished = true;
                        break;
                    }

                    // 正常增量
                    if (typeof data.content === "string" && data.content) {
                        // 第一次收到内容时才创建 AI 气泡，避免错误/空流留下空气泡
                        if (!aiContentEl) {
                            aiContentEl = createAiMessage();
                        }

                        // 逐块追加，实现真实打字机
                        aiContentEl.textContent += data.content;
                        chatBox.scrollTop = chatBox.scrollHeight;
                    }
                } catch (err) {
                    // 单行 JSON 解析失败不拖垮整个流
                    console.warn("SSE JSON 解析失败:", dataStr, err);
                }
            }

            if (done) break;
        }
    } finally {
        // 收尾释放读取器；某些情况下 cancel 会报错，忽略即可
        try {
            await reader.cancel();
        } catch (err) {
            // ignore
        }
    }

    if (!aiContentEl) {
        appendSystemMessage("⚠️ 未收到回答内容。", true);
    }
}

// 5. 表单提交：调用流式接口
chatForm.addEventListener("submit", async function (event) {
    event.preventDefault();

    // 生成中防重复提交
    if (sendBtn.disabled) return;

    const text = msgInput.value.trim();
    if (!text) {
        msgInput.focus();
        return;
    }

    if (currentController) {
        currentController.abort();
        currentController = null;
    }
    // 追加用户消息
    const userMsg = document.createElement("p");
    userMsg.className = "user-msg";
    userMsg.textContent = "我：" + text;
    chatBox.appendChild(userMsg);


    msgInput.value = "";
    msgInput.focus();
    chatBox.scrollTop = chatBox.scrollHeight;

    // 生成中 UI 状态
    sendBtn.disabled = true;
    sendBtn.textContent = "生成中...";
    clearBtn.disabled = true;
    // 停止/抢占第9节实现；当前先禁用
    stopBtn.disabled = false;

    const myController = new AbortController();
    currentController = myController;

    try {
        const response = await fetch("/api/chat/stream", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: text }),
          signal: myController.signal
        });

        // 非 2xx：后端返回普通 JSON 错误，不是 SSE
        if (!response.ok) {
            let errMsg = "请求失败，状态码：" + response.status;
            try {
                const errData = await response.json();
                if (errData && errData.msg) {
                    errMsg = errData.msg;
                }
            } catch (e) {
                // 非 JSON 错误保留默认提示
            }
            appendSystemMessage("❌ " + errMsg, true);
            return;
        }

        if (!response.body) {
            appendSystemMessage("❌ 当前浏览器不支持 ReadableStream。", true);
            return;
        }

        // 读取 SSE 并逐字追加
        await readSSE(response);

    } catch (error) {
      if (error.name === "AbortError") {
        appendSystemMessage("⏹ 已停止生成");
        return;
      }
      appendSystemMessage("❌ 网络异常：" + error.message, true);
    } finally {
        // 无论成功失败都恢复 UI
        sendBtn.disabled = false;
        sendBtn.textContent = "发送";
        clearBtn.disabled = false;
        stopBtn.disabled = true;
        msgInput.focus();
    }
});

// 6. 停止按钮：第9节实现 AbortController 真正中断
// 当前只占位，避免学生误以为已可停止
stopBtn.addEventListener("click", function () {
  if (currentController) {
    currentController.abort(); // 踩刹车
  }
});

// 7. 清空聊天记录
clearBtn.addEventListener("click", function () {
    // 生成中按钮已 disabled，不会触发清空
    chatBox.textContent = "";

    appendSystemMessage("你好！我是 AI 客服，请问有什么可以帮你？");

    msgInput.value = "";
    msgInput.focus();
});

// 8. 可选：Enter 发送，Shift+Enter 换行
msgInput.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        // 生成中直接忽略
        if (sendBtn.disabled) return;
        if (typeof chatForm.requestSubmit === "function") {
            chatForm.requestSubmit();
        } else {
            chatForm.dispatchEvent(new Event("submit", { cancelable: true }));
        }
    }
});
