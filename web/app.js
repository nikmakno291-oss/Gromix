const $ = (id) => document.getElementById(id);
const chat = $('chat');
const form = $('chatForm');
const input = $('message');
const panel = $('settingsPanel');

function addMessage(role, text) {
  const node = document.createElement('div');
  node.className = 'message ' + role;
  const label = document.createElement('div');
  label.className = 'message-label';
  label.textContent = role === 'user' ? 'ВЫ' : 'GROMIX';
  const body = document.createElement('div');
  body.textContent = text;
  node.append(label, body);
  chat.append(node);
  chat.scrollTop = chat.scrollHeight;
}

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...options });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Ошибка запроса');
  return data;
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message) return;
  addMessage('user', message);
  input.value = '';
  $('send').disabled = true;
  const waiting = document.createElement('div');
  waiting.className = 'message bot';
  waiting.textContent = 'Gromix думает…';
  chat.append(waiting);
  try {
    const result = await api('/api/chat', { method: 'POST', body: JSON.stringify({ message }) });
    waiting.remove();
    addMessage('bot', result.answer);
  } catch (error) {
    waiting.remove();
    addMessage('bot', 'Ошибка: ' + error.message);
  } finally {
    $('send').disabled = false;
    input.focus();
  }
});

$('settingsToggle').addEventListener('click', () => panel.classList.remove('hidden'));
$('closeSettings').addEventListener('click', () => panel.classList.add('hidden'));
$('clearChat').addEventListener('click', async () => {
  if (!confirm('Очистить сохранённую память Gromix?')) return;
  await api('/api/clear-memory', { method: 'POST', body: '{}' });
  chat.innerHTML = '<div class="welcome"><div class="orb">✦</div><h2>Новый диалог</h2><p>Память очищена. Начнём заново!</p></div>';
});

document.querySelectorAll('[data-prompt]').forEach(button => {
  button.addEventListener('click', () => { input.value = button.dataset.prompt; input.focus(); });
});

$('saveSettings').addEventListener('click', async () => {
  const settings = {
    mode: $('mode').value,
    tone: $('tone').value,
    answer_length: $('answer_length').value,
    humor: $('humor').checked,
    memory_enabled: $('memory_enabled').checked,
    ollama_enabled: $('ollama_enabled').checked,
    ollama_url: $('ollama_url').value.trim(),
    ollama_model: $('ollama_model').value.trim()
  };
  try {
    await api('/api/settings', { method: 'POST', body: JSON.stringify(settings) });
    $('settingsStatus').textContent = 'Настройки сохранены ✓';
  } catch (error) {
    $('settingsStatus').textContent = error.message;
  }
});

(async function init() {
  try {
    const settings = await api('/api/settings');
    for (const key of ['mode', 'tone', 'answer_length', 'ollama_url', 'ollama_model']) $(key).value = settings[key];
    for (const key of ['humor', 'memory_enabled', 'ollama_enabled']) $(key).checked = Boolean(settings[key]);
    const history = await api('/api/history');
    if (history.items.length) {
      chat.innerHTML = '';
      history.items.forEach(item => { addMessage('user', item.user); addMessage('bot', item.assistant); });
    }
  } catch (error) {
    addMessage('bot', 'Не удалось загрузить настройки: ' + error.message);
  }
})();

input.addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});
