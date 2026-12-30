const chat_form = document.getElementById("chat-form"); // form表单
const chat_input = document.getElementById("msg-input"); // 输入框
const chatBox = document.getElementById("chat-box");   // 消息区
const sendBtn = document.getElementById("send-btn");   // 发送按钮
const clearBtn = document.getElementById("clear-btn"); // 清空按钮
const stopBtn = document.getElementById('stop-btn');
const fetchBtn = document.getElementById("fetch-btn");
let typingTimer = null; // 保存打字机定时器 id，方便清理
let thinkingTime = null


chat_form.addEventListener('submit',function(e){
    e.preventDefault();
    
    if (sendBtn.disabled) {
      return;
    }
    
    const text = chat_input.value.trim();
    if (!text) {
    chat_input.focus();
    return;
    }

    if (thinkingTime !== null || typingTimer !== null ){
        stopGenerating(false);

    }

    const input_value =chat_input.value;
    chat_input.value='';
    chat_input.focus()
    const msg = document.createElement("p");

    msg.className='user-msg';
    msg.textContent='我：'+input_value;

    chatBox.appendChild(msg);
    
    chatBox.scrollTop = chatBox.scrollHeight;
    document.getElementById("chat-box").scrollTop;
    
    // sendBtn.disabled = true;
    sendBtn.textContent = "发送中...";
    stopBtn.disabled=false;

    thinkingTime=setTimeout(function () {
        const aiContentEl = createAImessage();
        const reply_text ="收到你的问题：“" + text + "”。这是本地模拟的 AI 回复，后续接入 FastAPI 后会返回真实大模型内容。";

        let index=0;
        typingTimer=setInterval(function(){
            if(index<reply_text.length){
                aiContentEl.textContent += reply_text.charAt(index);
                index++;
            }
            else{
                clearInterval(typingTimer);
                typingTimer=null;
                stopBtn.disabled= true;
            }
        },50)

        chatBox.scrollTop = chatBox.scrollHeight;

        sendBtn.disabled = false;
        sendBtn.textContent = "发送";
        
    }, 1000);

})

chat_input.addEventListener('keydown',function (e) {
  if (e.key === 'Enter' &&  !e.shiftKey) {
    e.preventDefault() 
    chat_form.requestSubmit()
  }

});

function createAImessage(){
    const ai_msg = document.createElement("div");
    ai_msg.className='ai-msg';

    const img = document.createElement('img');
    img.className='avatar';
    img.src='/static/img/uploads/pic.jpg';
    img.alt='AI 客服头像';

    const i_ai_msg = document.createElement('div');
    i_ai_msg.className='bubble';

    const h3 = document.createElement('h3');
    h3.textContent='AI 客服';

    const p = document.createElement('p');
    

    const time = document.createElement('span');
    time.className='time';
    time.textContent='刚刚';

    i_ai_msg.appendChild(h3);
    i_ai_msg.appendChild(p);
    i_ai_msg.appendChild(time);

    ai_msg.appendChild(img);
    ai_msg.appendChild(i_ai_msg);

    chatBox.appendChild(ai_msg);
    chatBox.scrollTop=chatBox.scrollHeight

    return p;

}

clearBtn.addEventListener('click',function() {
    if (typingTimer!==null){
        clearInterval(typingTimer);
        typingTimer=null;
    }

    chatBox.textContent='';

    const sysmsg=document.createElement('p');
    sysmsg.className='sys-msg';
    sysmsg.textContent='你好！我是 AI 客服，请问有什么可以帮你？';
    chatBox.appendChild(sysmsg);

    sendBtn.disabled=false;
    sendBtn.textContent='发送';
    chat_input='';
    chat_input.focus();
});

function stopGenerating(showTip = true){
    
    if (thinkingTime!==null){
        clearInterval(thinkingTime);
        thinkingTime=null;
    }
    
    if (typingTimer!==null){
        clearInterval(typingTimer);
        typingTimer=null;
    }

    if (showTip){
        const tip = document.createElement('p');
        tip.className='sys-msg';
        tip.textContent='已停止生成。';
        chatBox.appendChild(tip);
        chatBox.scrollTop=chatBox.scrollHeight;
    }

    sendBtn.disabled=false;
    sendBtn.textContent='发送';
    stopBtn.disabled=true;
    chatBox.focus();
}

stopBtn.addEventListener("click", function () {
    stopGenerating();
});

function testPublicFetch() {
    const question = chat_input.value.trim() || "前端 fetch 公开接口测试";

    // 请求期间禁用按钮，防止重复点击
    fetchBtn.disabled = true;

    // 添加一条系统提示
    const sysmsg = document.createElement("p")
    sysmsg.className = "sys-msg"
    sysmsg.textContent = "⏳ 正在请求公开测试接口..."
    chatBox.appendChild(sysmsg)

    fetch("/api/chat", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        // JSON.stringify：把 JS 对象转成 JSON 字符串作为请求体，强制要求
        body: JSON.stringify({
            question: question
        })
    })
    .then(function (response) {
        // response.ok 表示 HTTP 状态码是否在 200-299
        if (!response.ok) {
            throw new Error("HTTP 状态码错误：" + response.status);
        }
        // 解析响应 JSON，返回下一个 Promise
        return response.json();
    })
    .then(function (data) {
        // httpbin 会把发送的 JSON 回显到 data.json 中
        const echoed = data.json || {};

        // 复用 AI 气泡展示返回结果
        const aiContentEl = createAImessage();
        aiContentEl.textContent =
            "✅ Fetch 成功，服务器收到：" +
            JSON.stringify(echoed) +
            "（状态：" + (data.headers ? "已回显" : "成功") + "）";
        chatBox.scrollTop = chatBox.scrollHeight;
    })
    .catch(function (error) {
        // 网络错误、跨域、状态码非 2xx、JSON 解析失败都会到这里
        sysmsg.textContent = "❌ Fetch 接口测试失败：" + error.message;
        chatBox.appendChild(sysmsg)
        chatBox.scrollTop = chatBox.scrollHeight;
    })
    .finally(function () {
        fetchBtn.disabled = false;
    });
}

fetchBtn.addEventListener("click", testPublicFetch);