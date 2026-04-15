/**
 * A1 Telekom Voice Bot – Frontend
 *
 * Features:
 *  - Creates a session via POST /api/session
 *  - Connects WebSocket /ws/{session_id}
 *  - Voice input via Web Speech API (SpeechRecognition)
 *  - Voice output via Web Speech API (SpeechSynthesis)
 *  - Text input fallback
 *  - Debug panel (?debug=1 in URL)
 */

(function () {
  'use strict';

  // ─── DOM refs ────────────────────────────────────────────────────────────
  const chatContainer = document.getElementById('chatContainer');
  const micBtn        = document.getElementById('micBtn');
  const micLabel      = document.getElementById('micLabel');
  const textInput     = document.getElementById('textInput');
  const sendBtn       = document.getElementById('sendBtn');
  const statusDot     = document.getElementById('statusDot');
  const statusText    = document.getElementById('statusText');
  const voiceOutput   = document.getElementById('voiceOutput');
  const debugPanel    = document.getElementById('debugPanel');
  const debugContent  = document.getElementById('debugContent');
  const refreshDebug  = document.getElementById('refreshDebug');

  // ─── State ───────────────────────────────────────────────────────────────
  let sessionId   = null;
  let ws          = null;
  let recognition = null;
  let isListening = false;
  let isBotSpeaking = false;

  // ─── Debug panel ─────────────────────────────────────────────────────────
  if (new URLSearchParams(location.search).get('debug') === '1') {
    debugPanel.hidden = false;
  }
  refreshDebug && refreshDebug.addEventListener('click', fetchDebugState);

  async function fetchDebugState() {
    if (!sessionId) return;
    try {
      const res = await fetch(`/api/session/${sessionId}/state`);
      const data = await res.json();
      debugContent.textContent = JSON.stringify(data, null, 2);
    } catch (e) {
      debugContent.textContent = 'Fehler: ' + e.message;
    }
  }

  // ─── Status helpers ───────────────────────────────────────────────────────
  function setStatus(state, label) {
    statusDot.className = 'status-dot ' + state;
    statusText.textContent = label;
  }

  function enableControls() {
    micBtn.disabled   = false;
    textInput.disabled = false;
    sendBtn.disabled  = false;
  }

  function disableControls() {
    micBtn.disabled   = true;
    textInput.disabled = true;
    sendBtn.disabled  = true;
  }

  // ─── Chat bubbles ─────────────────────────────────────────────────────────
  let thinkingBubble = null;

  function appendMessage(role, text) {
    const el = document.createElement('div');
    el.className = `message ${role}`;
    el.textContent = text;
    chatContainer.appendChild(el);
    chatContainer.scrollTop = chatContainer.scrollHeight;
    return el;
  }

  function showThinking() {
    if (thinkingBubble) return;
    thinkingBubble = document.createElement('div');
    thinkingBubble.className = 'message thinking';
    thinkingBubble.innerHTML =
      'Anna denkt nach <span class="thinking-dots"><span></span><span></span><span></span></span>';
    chatContainer.appendChild(thinkingBubble);
    chatContainer.scrollTop = chatContainer.scrollHeight;
  }

  function hideThinking() {
    if (thinkingBubble) {
      thinkingBubble.remove();
      thinkingBubble = null;
    }
  }

  // ─── Speech synthesis ─────────────────────────────────────────────────────
  function speak(text) {
    if (!voiceOutput.checked) return;
    if (!('speechSynthesis' in window)) return;

    // Cancel any ongoing speech
    window.speechSynthesis.cancel();

    const utterance = new SpeechSynthesisUtterance(text);

    // Prefer a German voice if available
    const voices = window.speechSynthesis.getVoices();
    const deVoice = voices.find(v => v.lang.startsWith('de'));
    if (deVoice) utterance.voice = deVoice;

    utterance.lang  = 'de-AT';
    utterance.rate  = 1.05;
    utterance.pitch = 1.0;

    utterance.onstart = () => {
      isBotSpeaking = true;
      setStatus('speaking', 'Anna spricht…');
    };
    utterance.onend = () => {
      isBotSpeaking = false;
      setStatus('connected', 'Bereit');
    };
    utterance.onerror = () => {
      isBotSpeaking = false;
      setStatus('connected', 'Bereit');
    };

    window.speechSynthesis.speak(utterance);
  }

  // Voices may load asynchronously
  window.speechSynthesis && window.speechSynthesis.addEventListener('voiceschanged', () => {});

  // ─── Speech recognition ───────────────────────────────────────────────────
  function initSpeechRecognition() {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      micBtn.title = 'Spracherkennung nicht unterstützt – bitte tippen';
      return;
    }

    recognition = new SpeechRecognition();
    recognition.lang        = 'de-AT';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition.continuous  = false;

    recognition.onstart = () => {
      isListening = true;
      micBtn.classList.add('listening');
      micLabel.textContent = 'Zuhören…';
      setStatus('listening', 'Zuhören…');
    };

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript.trim();
      if (transcript) sendUserMessage(transcript);
    };

    recognition.onerror = (event) => {
      console.warn('Speech error:', event.error);
      if (event.error !== 'no-speech' && event.error !== 'aborted') {
        setStatus('connected', 'Bereit');
      }
    };

    recognition.onend = () => {
      isListening = false;
      micBtn.classList.remove('listening');
      micLabel.textContent = 'Sprechen';
      if (!isBotSpeaking) setStatus('connected', 'Bereit');
    };
  }

  // ─── Send message ─────────────────────────────────────────────────────────
  function sendUserMessage(text) {
    if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;

    appendMessage('user', text);
    disableControls();

    ws.send(JSON.stringify({ type: 'user_message', text }));
  }

  // ─── Mic button ───────────────────────────────────────────────────────────
  micBtn.addEventListener('click', () => {
    if (!recognition) {
      // Fallback: focus text input
      textInput.focus();
      return;
    }
    if (isListening) {
      recognition.stop();
    } else {
      // Stop bot speech before listening
      window.speechSynthesis && window.speechSynthesis.cancel();
      try { recognition.start(); } catch (_) {}
    }
  });

  // ─── Text input ───────────────────────────────────────────────────────────
  sendBtn.addEventListener('click', () => {
    const text = textInput.value.trim();
    if (!text) return;
    textInput.value = '';
    sendUserMessage(text);
  });

  textInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendBtn.click();
    }
  });

  // ─── WebSocket ────────────────────────────────────────────────────────────
  function connectWebSocket(sid) {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    const url   = `${proto}://${location.host}/ws/${sid}`;
    ws = new WebSocket(url);

    ws.onopen = () => {
      setStatus('connected', 'Bereit');
      enableControls();
      if (debugPanel && !debugPanel.hidden) fetchDebugState();
    };

    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);

      if (msg.type === 'thinking') {
        showThinking();
        setStatus('thinking', 'Anna denkt nach…');
        return;
      }

      if (msg.type === 'bot_message') {
        hideThinking();
        appendMessage('bot', msg.text);
        speak(msg.text);
        enableControls();
        setStatus('connected', 'Bereit');
        if (debugPanel && !debugPanel.hidden) fetchDebugState();
        return;
      }

      if (msg.type === 'error') {
        hideThinking();
        appendMessage('bot', msg.text);
        enableControls();
        setStatus('connected', 'Bereit');
      }
    };

    ws.onerror = () => {
      setStatus('', 'Verbindungsfehler');
      hideThinking();
      enableControls();
    };

    ws.onclose = () => {
      setStatus('', 'Verbindung getrennt');
      disableControls();
      // Attempt reconnect after 3 s
      setTimeout(() => initSession(), 3000);
    };
  }

  // ─── Session bootstrap ────────────────────────────────────────────────────
  async function initSession() {
    setStatus('', 'Verbinde…');
    disableControls();

    try {
      const res  = await fetch('/api/session', { method: 'POST' });
      const data = await res.json();
      sessionId  = data.session_id;

      // Show greeting bubble immediately (no WS round-trip needed)
      appendMessage('bot', data.greeting);
      speak(data.greeting);

      connectWebSocket(sessionId);
    } catch (err) {
      setStatus('', 'Serverfehler – bitte neu laden');
      console.error('Session init failed:', err);
    }
  }

  // ─── Boot ─────────────────────────────────────────────────────────────────
  initSpeechRecognition();
  initSession();
})();
