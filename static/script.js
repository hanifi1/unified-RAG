document.addEventListener('DOMContentLoaded', () => {
    const chatMessages = document.getElementById('chat-messages');
    const userInput = document.getElementById('user-input');
    const sendBtn = document.getElementById('send-btn');
    const fileUpload = document.getElementById('file-upload');
    const fileList = document.getElementById('file-list');
    const clearChatBtn = document.getElementById('clear-chat');
    const notifications = document.getElementById('notifications');

    let isProcessing = false;

    // Auto-resize textarea
    userInput.addEventListener('input', () => {
        userInput.style.height = 'auto';
        userInput.style.height = userInput.scrollHeight + 'px';
        sendBtn.disabled = userInput.value.trim() === '' || isProcessing;
    });

    // Handle initial load
    loadFiles();

    // Send Message
    async function sendMessage() {
        const text = userInput.value.trim();
        if (!text || isProcessing) return;

        addMessage('user', text);
        userInput.value = '';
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
            } else {
                showNotification('Error: ' + data.detail, 'error');
                addMessage('assistant', 'Sorry, I encountered an error processing your request.');
            }
        } catch (error) {
            removeElement(typingId);
            showNotification('Failed to connect to server', 'error');
            addMessage('assistant', 'I cannot reach the server right now. Please check if the backend is running.');
        } finally {
            setProcessing(false);
        }
    }

    sendBtn.addEventListener('click', sendMessage);
    userInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // File Upload
    fileUpload.addEventListener('change', async (e) => {
        const files = e.target.files;
        if (!files.length) return;

        for (const file of files) {
            showNotification(`Uploading ${file.name}...`, 'info');
            
            const formData = new FormData();
            formData.append('file', file);
            formData.append('user_id', 'web_user');

            try {
                const response = await fetch('/upload', {
                    method: 'POST',
                    body: formData
                });

                const data = await response.json();
                if (response.ok) {
                    showNotification(data.message, 'success');
                    loadFiles();
                } else {
                    showNotification(data.detail || 'Upload failed', 'error');
                }
            } catch (error) {
                showNotification(`Failed to upload ${file.name}`, 'error');
            }
        }
        fileUpload.value = ''; // Reset input
    });

    // Load Files from API
    async function loadFiles() {
        try {
            const response = await fetch('/files');
            const files = await response.json();
            
            fileList.innerHTML = '';
            
            if (files.length === 0) {
                fileList.innerHTML = '<li class="text-muted">No files uploaded.</li>';
                return;
            }

            files.forEach(file => {
                const li = document.createElement('li');
                li.className = 'file-item';
                
                const icon = getFileIcon(file.type);
                const date = new Date(file.uploaded_at).toLocaleDateString();
                
                li.innerHTML = `
                    <div class="file-icon"><i class="fas ${icon}"></i></div>
                    <div class="file-info">
                        <div class="file-name" title="${file.filename}">${file.filename}</div>
                        <div class="file-meta">ID: ${file.id} • ${file.type.toUpperCase()} • ${date}</div>
                    </div>
                    <button class="delete-file" data-id="${file.id}"><i class="fas fa-trash"></i></button>
                `;
                
                li.querySelector('.delete-file').addEventListener('click', (e) => {
                    e.stopPropagation();
                    deleteFile(file.id, file.filename);
                });
                
                fileList.appendChild(li);
            });
        } catch (error) {
            fileList.innerHTML = '<li class="text-muted">Failed to load files.</li>';
        }
    }

    async function deleteFile(id, name) {
        if (!confirm(`Are you sure you want to delete "${name}"?`)) return;

        try {
            const response = await fetch(`/files/${id}`, { method: 'DELETE' });
            const data = await response.json();
            
            if (response.ok) {
                showNotification(data.message, 'success');
                loadFiles();
            } else {
                showNotification(data.detail || 'Delete failed', 'error');
            }
        } catch (error) {
            showNotification('Failed to delete file', 'error');
        }
    }

    // UI Helpers
    function addMessage(role, content) {
        const div = document.createElement('div');
        div.className = `message ${role}`;
        
        // Convert Markdown-style formatting to HTML
        const htmlContent = formatMessage(content);
        
        div.innerHTML = `
            <div class="message-content">
                ${htmlContent}
            </div>
        `;
        chatMessages.appendChild(div);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return div;
    }

    function formatMessage(text) {
        if (!text) return '';
        
        // Basic Markdown-like formatting
        let formatted = text
            // Escape HTML
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            // Tables (very basic)
            .replace(/\|(.+)\|/g, (match) => {
                if (match.includes('---')) return '<hr>';
                return match; // Keep as is for now, complex to render perfectly without a lib
            })
            // Code blocks
            .replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
            // Bold
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            // Newlines
            .replace(/\n/g, '<br>');
            
        return formatted;
    }

    function addTypingIndicator() {
        const id = 'typing-' + Date.now();
        const div = document.createElement('div');
        div.id = id;
        div.className = 'message assistant';
        div.innerHTML = `
            <div class="message-content">
                <div class="typing-indicator">
                    <span class="typing-dot"></span>
                    <span class="typing-dot"></span>
                    <span class="typing-dot"></span>
                </div>
            </div>
        `;
        chatMessages.appendChild(div);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return id;
    }

    function removeElement(id) {
        const el = document.getElementById(id);
        if (el) el.remove();
    }

    function setProcessing(bool) {
        isProcessing = bool;
        sendBtn.disabled = bool || userInput.value.trim() === '';
    }

    function showNotification(message, type = 'info') {
        const div = document.createElement('div');
        div.className = `notification ${type}`;
        
        let icon = 'info-circle';
        if (type === 'success') icon = 'check-circle';
        if (type === 'error') icon = 'exclamation-circle';
        
        div.innerHTML = `
            <i class="fas fa-${icon}"></i>
            <span>${message}</span>
        `;
        
        notifications.appendChild(div);
        
        setTimeout(() => {
            div.style.animation = 'slideIn 0.3s ease reverse forwards';
            setTimeout(() => div.remove(), 300);
        }, 4000);
    }

    function getFileIcon(type) {
        const t = type.toLowerCase();
        if (t === 'pdf') return 'fa-file-pdf';
        if (['csv', 'xls', 'xlsx'].includes(t)) return 'fa-file-excel';
        if (t === 'docx') return 'fa-file-word';
        return 'fa-file-alt';
    }

    clearChatBtn.addEventListener('click', () => {
        if (confirm('Clear all messages?')) {
            chatMessages.innerHTML = '';
            addMessage('assistant', 'Chat cleared. How can I help you today?');
        }
    });
});
