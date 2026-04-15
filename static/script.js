document.addEventListener('DOMContentLoaded', () => {
    const chatContainer = document.getElementById('chat-container');
    const userInput = document.getElementById('user-input');
    const sendBtn = document.getElementById('send-btn');
    const fileInput = document.getElementById('file-input');
    const uploadBtn = document.getElementById('upload-btn');
    const fileList = document.getElementById('file-list');
    const clearChatBtn = document.getElementById('clear-chat');
    const notificationContainer = document.getElementById('notification-container');

    // Handle initial load
    loadFiles();
    loadChatHistory();

    // Auto-refresh file list every 10 seconds
    setInterval(loadFiles, 10000);

    // Send Message
    async function sendMessage() {
        const text = userInput.value.trim();
        if (!text) return;

        addMessage('user', text);
        userInput.value = '';
        saveChatHistory();
        userInput.style.height = 'auto';
        sendBtn.disabled = true;
        setProcessing(true);

        const typingId = addTypingIndicator();

        try {
            const response = await fetch('/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: text })
            });

            const data = await response.json();
            removeElement(typingId);
            
            if (response.ok) {
                addMessage('assistant', data.response);
                saveChatHistory();
                // Refresh file list if a deletion occurred via chat
                if (data.query_type === 'delete') {
                    loadFiles();
                }
            } else {
                showNotification('Error: ' + data.detail, 'error');
                addMessage('assistant', 'Sorry, I encountered an error processing your request.');
            }
        } catch (error) {
            console.error('Chat error:', error);
            removeElement(typingId);
            addMessage('assistant', 'Network error. Please try again.');
        } finally {
            sendBtn.disabled = false;
            setProcessing(false);
        }
    }

    // Event Listeners
    sendBtn.addEventListener('click', sendMessage);
    userInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // Auto-resize textarea
    userInput.addEventListener('input', () => {
        userInput.style.height = 'auto';
        userInput.style.height = userInput.scrollHeight + 'px';
    });

    uploadBtn.addEventListener('click', () => fileInput.click());
    
    fileInput.addEventListener('change', async () => {
        if (!fileInput.files.length) return;
        
        const files = Array.from(fileInput.files);
        for (const file of files) {
            await uploadFile(file);
        }
        fileInput.value = '';
    });

    clearChatBtn.addEventListener('click', () => {
        if (confirm('Are you sure you want to clear the chat history?')) {
            clearChat();
        }
    });

    // Helper Functions
    function addMessage(role, content) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}`;
        
        // Simple Markdown-to-HTML conversion
        const formattedContent = content
            .replace(/\n\n/g, '<br><br>')
            .replace(/\n/g, '<br>')
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            .replace(/`(.*?)`/g, '<code>$1</code>');

        messageDiv.innerHTML = `<div class="bubble">${formattedContent}</div>`;
        chatContainer.appendChild(messageDiv);
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    function addTypingIndicator() {
        const id = 'typing-' + Date.now();
        const typingDiv = document.createElement('div');
        typingDiv.className = 'message assistant typing';
        typingDiv.id = id;
        typingDiv.innerHTML = `
            <div class="bubble">
                <div class="typing-dots">
                    <span></span><span></span><span></span>
                </div>
            </div>
        `;
        chatContainer.appendChild(typingDiv);
        chatContainer.scrollTop = chatContainer.scrollHeight;
        return id;
    }

    function removeElement(id) {
        const el = document.getElementById(id);
        if (el) el.remove();
    }

    function setProcessing(isProcessing) {
        if (isProcessing) {
            uploadBtn.classList.add('processing');
            uploadBtn.innerText = 'Processing...';
        } else {
            uploadBtn.classList.remove('processing');
            uploadBtn.innerText = '+ Upload File';
        }
    }

    async function uploadFile(file) {
        const formData = new FormData();
        formData.append('file', file);
        
        showNotification(`Uploading ${file.name}...`, 'info');
        setProcessing(true);

        try {
            const response = await fetch('/upload', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();
            
            if (response.ok) {
                showNotification(`Success: ${file.name} ready.`, 'success');
                loadFiles();
            } else {
                showNotification(`Error: ${data.detail}`, 'error');
            }
        } catch (error) {
            showNotification('Upload failed. Check connection.', 'error');
        } finally {
            setProcessing(false);
        }
    }

    async function loadFiles() {
        try {
            const response = await fetch('/files');
            const files = await response.json();
            
            fileList.innerHTML = '';
            
            if (files.length === 0) {
                fileList.innerHTML = '<div class="no-files">No documents uploaded yet.</div>';
                return;
            }

            files.forEach(file => {
                const card = document.createElement('div');
                card.className = 'file-card';
                card.innerHTML = `
                    <div class="file-icon">${getFileIcon(file.type)}</div>
                    <div class="file-info">
                        <div class="file-name">${file.filename}</div>
                        <div class="file-meta">ID: ${file.id} • ${file.type.toUpperCase()} • ${new Date(file.uploaded_at).toLocaleDateString()}</div>
                    </div>
                `;
                fileList.appendChild(card);
            });
        } catch (error) {
            console.error('Failed to load files:', error);
        }
    }

    function getFileIcon(type) {
        switch(type) {
            case 'pdf': return '📄';
            case 'docx': return '📝';
            case 'csv':
            case 'xls':
            case 'xlsx': return '📊';
            default: return '📁';
        }
    }

    function showNotification(message, type = 'info') {
        const id = 'notif-' + Date.now();
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.id = id;
        notification.innerText = message;
        
        notificationContainer.appendChild(notification);
        
        setTimeout(() => {
            notification.classList.add('fade-out');
            setTimeout(() => removeElement(id), 500);
        }, 3000);
    }

    function saveChatHistory() {
        const messages = [];
        const bubbleElements = chatContainer.querySelectorAll('.message');
        bubbleElements.forEach(el => {
            if (el.classList.contains('typing')) return;
            const role = el.classList.contains('user') ? 'user' : 'assistant';
            const content = el.querySelector('.bubble').innerHTML;
            messages.push({ role, content });
        });
        localStorage.setItem('chat_history', JSON.stringify(messages));
    }

    function loadChatHistory() {
        const saved = localStorage.getItem('chat_history');
        if (saved) {
            const messages = JSON.parse(saved);
            chatContainer.innerHTML = ''; // Clear initial message
            messages.forEach(msg => {
                const messageDiv = document.createElement('div');
                messageDiv.className = `message ${msg.role}`;
                messageDiv.innerHTML = `<div class="bubble">${msg.content}</div>`;
                chatContainer.appendChild(messageDiv);
            });
            chatContainer.scrollTop = chatContainer.scrollHeight;
        }
    }

    function clearChat() {
        chatContainer.innerHTML = '';
        addMessage('assistant', "Hello! I'm your RAG Agent. Upload documents on the left and ask me anything about them.");
        localStorage.removeItem('chat_history');
    }
});
