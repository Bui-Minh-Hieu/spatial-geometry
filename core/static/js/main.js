document.addEventListener('DOMContentLoaded', () => {
    const solveBtn = document.getElementById('solve-btn');
    const input = document.getElementById('problem-input');
    const chatArea = document.getElementById('chat-area');
    const showSolutionBtn = document.getElementById('show-solution-btn');
    const show3DBtn = document.getElementById('show-3d-btn');

    let lastResponse = null;

    solveBtn.addEventListener('click', async () => {
        const problem = input.value.trim();
        if (!problem) return alert('Vui lòng nhập đề bài!');
        appendMessage('user', problem);
        input.value = '';

        // Gọi API
        try {
            const res = await fetch('/api/solve/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ problem })
            });
            const data = await res.json();
            if (data.error) {
                appendMessage('bot', `❌ Lỗi: ${data.error}`);
            } else {
                lastResponse = data;
                appendMessage('bot', `✅ Kết quả: \\(${data.result}\\)`);
                showSolutionBtn.classList.remove('d-none');
                show3DBtn.classList.remove('d-none');

                // Lưu lịch sử mới lên sidebar (có thể reload hoặc render động)
                addHistoryItem(data.id, problem, data.result);
            }
        } catch (err) {
            appendMessage('bot', `❌ Lỗi kết nối: ${err.message}`);
        }
    });

    showSolutionBtn.addEventListener('click', () => {
        if (!lastResponse) return;
        // Chuyển đổi Markdown -> HTML (cần thư viện hoặc dùng regex đơn giản)
        const html = lastResponse.explanation.replace(/\*\*(.*?)\*\*/g, '<b>$1</b>').replace(/\n/g, '<br>');
        appendMessage('bot', html);
        MathJax.typesetPromise();
    });

    show3DBtn.addEventListener('click', () => {
        if (!lastResponse || !lastResponse.figure_html) return;
        appendMessage('bot', `<div>${lastResponse.figure_html}</div>`);
        // Plotly sẽ tự render vì đã có thẻ div chứa plotly
    });

    function appendMessage(sender, content) {
        const div = document.createElement('div');
        div.className = `mb-2 ${sender === 'user' ? 'user-msg' : 'bot-msg'}`;
        div.innerHTML = `<div class="alert ${sender==='user'?'alert-primary':'alert-success'} d-inline-block">${content}</div>`;
        chatArea.appendChild(div);
        chatArea.scrollTop = chatArea.scrollHeight;
    }

    function addHistoryItem(id, text, result) {
        const list = document.getElementById('history-list');
        const item = document.createElement('div');
        item.className = 'card mb-2 history-item';
        item.innerHTML = `
            <div class="card-body py-1 px-2">
                <small class="text-muted">${text.substring(0, 40)}</small>
                <p class="mb-0 fw-bold">${result}</p>
            </div>`;
        list.prepend(item);
    }

    // Khi click vào item lịch sử -> xem lại kết quả (có thể gọi API load history)
});