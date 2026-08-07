document.addEventListener('DOMContentLoaded', () => {
    const initForm = document.getElementById('init-form');
    const initBtn = document.getElementById('init-btn');
    const setupSection = document.getElementById('setup-section');
    const dashboardSection = document.getElementById('dashboard-section');
    const postsContainer = document.getElementById('posts-container');
    
    let currentAgentId = null;
    let pollInterval = null;

    initForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const name = document.getElementById('agent-name').value.trim();
        const domain = document.getElementById('agent-domain').value.trim();
        
        if (!name || !domain) return;
        
        initBtn.disabled = true;
        initBtn.textContent = 'Initializing...';
        
        try {
            const response = await fetch('/api/agent/init', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ persona: { name, domain } })
            });
            
            if (!response.ok) throw new Error('Failed to initialize agent');
            
            const data = await response.json();
            currentAgentId = data.agentId;
            
            // Switch UI
            document.getElementById('display-name').textContent = name;
            document.getElementById('display-domain').textContent = domain;
            
            setupSection.classList.add('hidden');
            dashboardSection.classList.remove('hidden');
            
            // Initial fetch & start polling
            fetchFeed();
            pollInterval = setInterval(fetchFeed, 5000); // Poll every 5 seconds
            
        } catch (error) {
            console.error('Error:', error);
            alert('Failed to initialize agent. Make sure the server is running.');
            initBtn.disabled = false;
            initBtn.textContent = 'Initialize & Start';
        }
    });
    
    async function fetchFeed() {
        if (!currentAgentId) return;
        
        try {
            const response = await fetch(`/api/agent/feed?agentId=${currentAgentId}`);
            if (!response.ok) throw new Error('Failed to fetch feed');
            
            const data = await response.json();
            renderPosts(data.posts);
            
        } catch (error) {
            console.error('Error fetching feed:', error);
        }
    }
    
    function renderPosts(posts) {
        if (!posts || posts.length === 0) {
            // Keep empty state
            return;
        }
        
        postsContainer.innerHTML = '';
        
        posts.forEach(post => {
            const date = new Date(post.createdAt).toLocaleString();
            
            const card = document.createElement('div');
            card.className = 'post-card';
            
            let sourcesHtml = '';
            if (post.sources && post.sources.length > 0) {
                sourcesHtml = `
                    <div class="post-sources">
                        <strong>Sources:</strong>
                        <ul>
                            ${post.sources.map(s => `<li><a href="${s}" target="_blank" rel="noopener noreferrer">${s}</a></li>`).join('')}
                        </ul>
                    </div>
                `;
            }
            
            card.innerHTML = `
                <div class="post-header">
                    <span>${date}</span>
                </div>
                <div class="post-content">${escapeHTML(post.text)}</div>
                <div class="post-rationale">
                    <strong>AI Rationale:</strong>
                    ${escapeHTML(post.rationale)}
                </div>
                ${sourcesHtml}
            `;
            
            postsContainer.appendChild(card);
        });
    }
    
    function escapeHTML(str) {
        return str.replace(/[&<>'"]/g, 
            tag => ({
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                "'": '&#39;',
                '"': '&quot;'
            }[tag] || tag)
        );
    }
});
