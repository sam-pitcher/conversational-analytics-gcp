import React, { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import './App.css';
import AgentManager from './AgentManager';
import TestManager from './TestManager';
import vegaEmbed from 'vega-embed';



const generateId = () => {
  try { if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID(); } catch(e) {}
  return Date.now().toString(36) + Math.random().toString(36).substring(2);
};

// --- Chart Renderer Component ---
const ChartRenderer = ({ jsonString }) => {
  const chartRef = useRef(null);
  const [errorMessage, setErrorMessage] = useState(null);
  let specToRender = null;
  let parseError = null;

  try {
    let parsedSpec = jsonString;
    // Handle string inputs from LLM or if backend returned a string
    if (typeof jsonString === 'string') {
      let cleanString = jsonString.trim();
      // Clean markdown code blocks
      if (cleanString.startsWith('```')) {
        cleanString = cleanString.replace(/^```(json)?|```$/g, '');
      }
      parsedSpec = JSON.parse(cleanString);
    }
    // If it's already an object, use it directly
    specToRender = { ...parsedSpec };
    
    // Clean up spec dimensions to ensure responsiveness
    delete specToRender.width;
    delete specToRender.height;
    specToRender.autosize = { type: 'fit', contains: 'padding' };
  } catch (e) {
    parseError = "Error parsing chart JSON: " + (e.message || "Unknown error");
  }

  useEffect(() => {
    if (specToRender && chartRef.current && !parseError) {
      try {
        setErrorMessage(null);
        const options = {
          mode: 'vega-lite',
          actions: { export: true, source: false, compiled: false, editor: false },
          width: 'container',
          config: specToRender.config || {}
        };
        vegaEmbed(chartRef.current, specToRender, options)
          .then(res => res.view.resize().run())
          .catch(err => {
            console.error("Vega Error:", err);
            setErrorMessage("Vega-Lite error: " + err.message);
          });
      } catch (err) {
        setErrorMessage("Vega library not loaded. " + err.message);
      }
    }
  }, [specToRender, parseError]);

  if (parseError || errorMessage) {
    return (
      <div className="chart-error">
        ⚠️ {parseError || errorMessage}
        <details>
          <summary>View Debug Data</summary>
          <pre style={{ fontSize: '10px', maxHeight: '150px', overflow: 'auto' }}>
            {JSON.stringify(jsonString, null, 2)}
          </pre>
        </details>
      </div>
    );
  }

  return (
    <div className="chart-container">
      <div className="chart-title">{specToRender?.description || "Data Visualization"}</div>
      <div ref={chartRef} className="chart-canvas" style={{ minHeight: '300px' }} />
    </div>
  );
};

// --- Main Application Component ---
const App = () => {
  const [input, setInput] = useState('');
  const [activeTab, setActiveTab] = useState('stream'); // 'stream', 'standard', 'comparison', 'manager'
  const [activeAgentId, setActiveAgentId] = useState(null);
  const [agents, setAgents] = useState([]);

  // States for different tabs
  const [messagesStream, setMessagesStream] = useState([]);
  const [messagesStandard, setMessagesStandard] = useState([]);
  const [messagesCompStream, setMessagesCompStream] = useState([]);
  const [messagesCompStandard, setMessagesCompStandard] = useState([]);

  const [isLoadingStream, setIsLoadingStream] = useState(false);
  const [isLoadingStandard, setIsLoadingStandard] = useState(false);

  const [sessionId, setSessionId] = useState('');
  const [showSettings, setShowSettings] = useState(false);
  const [backendStream, setBackendStream] = useState('http://127.0.0.1:8000');
  const [backendStandard, setBackendStandard] = useState('http://127.0.0.1:8001');
  const [thinkingMode, setThinkingMode] = useState('THINKING');

  // Comparison specific selections
  const [compAgentLeft, setCompAgentLeft] = useState('');
  const [compAgentRight, setCompAgentRight] = useState('');
  const [compBackendLeft, setCompBackendLeft] = useState('http://127.0.0.1:8000');
  const [compBackendRight, setCompBackendRight] = useState('http://127.0.0.1:8000');
  const [compSessionIdLeft, setCompSessionIdLeft] = useState('');
  const [compSessionIdRight, setCompSessionIdRight] = useState('');

  const fetchAgents = async () => {
    try {
      const response = await fetch(`${backendStream}/agents`);
      if (response.ok) {
        const data = await response.json();
        setAgents(data);
        // Set first agent as active if none selected
        if (!activeAgentId && data.length > 0) {
          const firstAgentId = data[0].name.split('/').pop();
          setActiveAgentId(firstAgentId);
          if (!compAgentLeft) setCompAgentLeft(firstAgentId);
          if (!compAgentRight && data.length > 1) {
            setCompAgentRight(data[1].name.split('/').pop());
          } else if (!compAgentRight) {
            setCompAgentRight(firstAgentId);
          }
        }
      }
    } catch (err) {
      console.error('Failed to fetch agents:', err);
    }
  };

  useEffect(() => {
    fetchAgents();
  }, [backendStream]);

  const chatContainerRef = useRef(null);
  const standardChatRef = useRef(null);
  const compStreamRef = useRef(null);
  const compStandardRef = useRef(null);

  // Auto-scroll logic
  const scrollToBottom = (ref) => {
    if (ref.current) {
      const { scrollHeight, clientHeight } = ref.current;
      ref.current.scrollTop = scrollHeight - clientHeight;
    }
  };

  useEffect(() => scrollToBottom(chatContainerRef), [messagesStream]);
  useEffect(() => scrollToBottom(standardChatRef), [messagesStandard]);
  useEffect(() => {
    scrollToBottom(compStreamRef);
    scrollToBottom(compStandardRef);
  }, [messagesCompStream, messagesCompStandard]);

  // Initialize Session ID
  useEffect(() => {
    const mainSession = generateId();
    setSessionId(mainSession);
    setCompSessionIdLeft(generateId());
    setCompSessionIdRight(generateId());
  }, []);

  const startNewChat = () => {
    setMessagesStream([]);
    setMessagesStandard([]);
    setMessagesCompStream([]);
    setMessagesCompStandard([]);
    setSessionId(generateId());
    setCompSessionIdLeft(generateId());
    setCompSessionIdRight(generateId());
  };

  // Reset session when agent changes to avoid 400 errors
  useEffect(() => {
    if (activeAgentId) {
      console.log('Agent changed, starting new session...');
      setSessionId(generateId());
      setMessagesStream([]); // Clear only CA API messages for now
    }
  }, [activeAgentId]);

  // Also reset comp sessions when comp agents change
  useEffect(() => {
    if (compAgentLeft) setCompSessionIdLeft(generateId());
  }, [compAgentLeft]);

  useEffect(() => {
    if (compAgentRight) setCompSessionIdRight(generateId());
  }, [compAgentRight]);

  const streamData = async (message, baseUrl, endpoint, setMessages, setLoading, overrideAgentId = null, overrideSessionId = null) => {
    setLoading(true);
    setMessages((prev) => [...prev, { role: 'user', content: message }]);

    try {
      const response = await fetch(`${baseUrl}/${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message,
          session_id: overrideSessionId || sessionId,
          agent_id: overrideAgentId || activeAgentId,
          thinking_mode: thinkingMode
        }),
      });

      if (!response.body) throw new Error("Response body is empty");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      const agentMessageId = Date.now() + Math.random();

      // Initialize agent message
      setMessages((prev) => [...prev, { id: agentMessageId, role: 'agent', content: [] }]);

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop();

        for (const line of lines) {
          if (!line.trim()) continue;
          try {
            const chunk = JSON.parse(line);
            setMessages((prevMessages) => {
              return prevMessages.map(msg => {
                if (msg.id === agentMessageId) {
                  return { ...msg, content: [...msg.content, chunk] };
                }
                return msg;
              });
            });
          } catch (e) {
            console.error(`Error parsing ${endpoint} stream line:`, e, "Line:", line);
          }
        }
      }
    } catch (e) {
      console.error(`${endpoint} Streaming error:`, e);
      setMessages((prev) => [...prev, { role: 'system', content: `Error: ${e.message}. Is Backend running?` }]);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim()) return;

    const userQuery = input.trim();
    setInput('');

    if (activeTab === 'stream') {
      streamData(userQuery, backendStream, 'chat_stream', setMessagesStream, setIsLoadingStream);
    } else if (activeTab === 'standard') {
      streamData(userQuery, backendStandard, 'chat', setMessagesStandard, setIsLoadingStandard);
    } else if (activeTab === 'comparison') {
      // Trigger both CA API streams with independent agents and backends
      streamData(userQuery, compBackendLeft, 'chat_stream', setMessagesCompStream, setIsLoadingStream, compAgentLeft, compSessionIdLeft);
      streamData(userQuery, compBackendRight, 'chat_stream', setMessagesCompStandard, setIsLoadingStandard, compAgentRight, compSessionIdRight);
    }
  };

  const handleFlagForModeling = async (chunk, msgIndex, column) => {
    // Determine which message list to use
    let msgs = messagesStream;
    let agentId = activeAgentId;
    let currentSessionId = sessionId;
    let currentBackend = backendStream;

    if (column === 'standard') {
      msgs = messagesStandard;
      agentId = 'standard_agent';
      currentBackend = backendStandard;
    } else if (column === 'left') {
      msgs = messagesCompStream;
      agentId = compAgentLeft;
      currentSessionId = compSessionIdLeft;
      currentBackend = compBackendLeft;
    } else if (column === 'right') {
      msgs = messagesCompStandard;
      agentId = compAgentRight;
      currentSessionId = compSessionIdRight;
      currentBackend = compBackendRight;
    }

    // Find the user query (should be the message before the current one)
    const userMsg = msgs[msgIndex - 1];
    const queryStr = userMsg?.role === 'user' ? userMsg.content : "Unknown Query";

    const payload = {
      conversation_id: currentSessionId,
      message_id: chunk.message_id,
      agent_id: agentId,
      query: queryStr,
      reason: chunk.response || chunk.content || "Manual flag",
      source: 'manual'
    };

    try {
      const resp = await fetch(`${currentBackend}/logs/gap`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (resp.ok) {
        alert("🚩 Flagged for modeling! Thank you.");
      } else {
        console.error("Failed to flag for modeling", await resp.text());
      }
    } catch (err) {
      console.error("Error flagging for modeling:", err);
    }
  };

  // --- Chunk Renderer ---
  const AgentChunkRenderer = ({ chunk, msgIndex, column }) => {
    if (!chunk) return null;

    const isMessage = chunk.type === 'message' || (chunk.role === 'model' && typeof chunk.content === 'string');

    if (chunk.type === 'sql') {
      return (
        <div className="sql-code-block">
          <div className="sql-header">
            <span>💾 <strong>Generated SQL</strong></span>
            <button className="copy-btn" onClick={() => navigator.clipboard.writeText(chunk.response)}>Copy</button>
          </div>
          <pre><code>{chunk.response}</code></pre>
        </div>
      );
    }

    if (chunk.type === 'table') {
      const data = chunk.data || [];
      const schema = chunk.schema?.fields || (data.length > 0 ? Object.keys(data[0]).map(k => ({ name: k })) : []);

      if (data.length === 0) return null;

      return (
        <div className="data-table-container">
          <div className="table-header">📊 <strong>Query Results</strong> ({data.length} rows)</div>
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  {schema.map((f, i) => <th key={i}>{f.name}</th>)}
                </tr>
              </thead>
              <tbody>
                {data.map((row, i) => (
                  <tr key={i}>
                    {schema.map((f, j) => <td key={j}>{String(row[f.name] ?? '')}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      );
    }

    if (chunk.type === 'thought') {
      return (
        <details className="thought-block">
          <summary className="thought-header">
            <span>🧠 <strong>{chunk.summary || 'Analyzing...'}</strong></span>
            {chunk.duration && <span className="tool-duration">({chunk.duration}s)</span>}
          </summary>
          <div className="thought-content markdown-body">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {chunk.response || "Calculating the best response..."}
            </ReactMarkdown>
          </div>
        </details>
      );
    }

    if (isMessage) {
      const text = chunk.response || chunk.content;
      if (!text) return null;
      return (
        <div className="text-content-wrapper">
          <div className="text-content markdown-body">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown>
          </div>
          <button
            className="flag-modeling-btn"
            onClick={() => handleFlagForModeling(chunk, msgIndex, column)}
            title="Flag for LookML Modeling"
          >
            🚩 Flag
          </button>
        </div>
      );
    }

    if (chunk.type === 'tool_call') {
      return (
        <div className="tool-executing compact">
          <small>⚙️ <strong>{chunk.tool_name}</strong>...</small>
          {chunk.args && (
            <details className="tool-args-details">
              <summary>View Payload</summary>
              <pre className="tool-args-block">
                {typeof chunk.args === 'object' ? JSON.stringify(chunk.args, null, 2) : chunk.args}
              </pre>
            </details>
          )}
        </div>
      );
    }

    if (chunk.type === 'tool_result' || chunk.type === 'chart') {
      const durationLabel = (chunk.tool_duration || chunk.duration) ? (
        <span className="tool-duration">({chunk.tool_duration || chunk.duration}s)</span>
      ) : null;

      if (chunk.type === 'chart') {
        const vegaConfig = chunk.content?.chart?.result?.vegaConfig;
        if (!vegaConfig) return null;
        return (
          <div className="chart-renderer-wrapper">
            <div className="tool-result-meta compact">📊 <strong>Visualization</strong> {durationLabel}</div>
            <ChartRenderer jsonString={vegaConfig} />
          </div>
        );
      }

      if (chunk.tool_name === 'create_chart') {
        const resultData = chunk.response?.result || chunk.response;
        return (
          <div className="chart-renderer-wrapper">
            <div className="tool-result-meta compact">⚙️ <strong>{chunk.tool_name}</strong> {durationLabel}</div>
            <ChartRenderer jsonString={resultData} />
          </div>
        );
      }

      const contentToRender = chunk.response || chunk.content;

      // Auto-detect table logic (for standard agent or any generic tool result)
      if (Array.isArray(contentToRender) && contentToRender.length > 0 && typeof contentToRender[0] === 'object' && contentToRender[0] !== null) {
        const schema = Object.keys(contentToRender[0]).map(k => ({ name: k }));
        return (
          <div className="data-table-container compact-table">
            <div className="tool-result-meta compact">⚙️ <strong>{chunk.tool_name || 'Result'}</strong> {durationLabel} ({contentToRender.length} rows)</div>
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    {schema.map((f, i) => <th key={i}>{f.name}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {contentToRender.map((row, i) => (
                    <tr key={i}>
                      {schema.map((f, j) => <td key={j}>{String(row[f.name] ?? '')}</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        );
      }

      return (
        <details className="tool-details compact">
          <summary className="tool-summary">
            ▸ <small><strong>{chunk.tool_name || 'Result'}</strong> {durationLabel}</small>
          </summary>
          <div className="tool-code-block markdown-body">
            {typeof contentToRender === 'object'
              ? <pre>{JSON.stringify(contentToRender, null, 2)}</pre>
              : <ReactMarkdown remarkPlugins={[remarkGfm]}>{String(contentToRender)}</ReactMarkdown>
            }
          </div>
        </details>
      );
    }

    if (chunk.type === 'error') {
      return (
        <div className="system-error">
          ⚠️ {typeof chunk.content === 'object' ? JSON.stringify(chunk.content) : chunk.content}
        </div>
      );
    }

    if (chunk.type === 'meta') {
      return (
        <div className="meta-info">
          <span>⏱️ Total: <strong>{chunk.time_taken}s</strong></span>
        </div>
      );
    }

    return null;
  };

  const renderMessages = (msgs, loading, containerRef, col = 'main') => (
    <main className="chat-main" ref={containerRef}>
      {msgs.length === 0 && (
        <div className="empty-state">
          <h3>Hello!</h3>
          <p>Ask a question about your data.</p>
        </div>
      )}

      {msgs.map((msg, index) => {
        const isUser = msg.role === 'user';
        return (
          <div key={index} className={`message-row ${isUser ? 'user' : 'agent'}`}>
            <div className="message-bubble">
              {isUser && <p>{msg.content}</p>}
              {!isUser && msg.role === 'system' && <div className="system-error">{msg.content}</div>}
              {!isUser && msg.role === 'agent' && (
                <div className="agent-content">
                  {msg.content.map((chunk, i) => <AgentChunkRenderer key={i} chunk={chunk} msgIndex={index} column={col} />)}
                  {loading && index === msgs.length - 1 && (
                    <div className="loading-dots">
                      {[1, 2, 3].map(d => <div key={d} className="dot"></div>)}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        );
      })}
    </main>
  );

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="header-brand">
          <div className="logo-box">CA</div>
          <div className="header-title"><h1>Conversational Analytics</h1></div>
        </div>
        <div className="status-indicator">
          <span className="status-dot"></span>
          <span>Connected</span>
        </div>
        <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
          <button
            className="settings-toggle"
            onClick={() => setShowSettings(!showSettings)}
            title="Backend Settings"
          >
            ⚙️
          </button>
          <button onClick={startNewChat} className="new-chat-button" disabled={isLoadingStream || isLoadingStandard}>
            + New Chat
          </button>
        </div>
      </header>

      {showSettings && (
        <div className="settings-panel">
          <div className="settings-header">🔧 Backend Configuration</div>
          <div className="settings-grid">
            <div className="setting-item">
              <label>CA API Backend (Port 8000?)</label>
              <input
                className="setting-input"
                value={backendStream}
                onChange={(e) => setBackendStream(e.target.value)}
                placeholder="http://127.0.0.1:8000"
              />
            </div>
            <div className="setting-item">
              <label>Google ADK Backend (Port 8001?)</label>
              <input
                className="setting-input"
                value={backendStandard}
                onChange={(e) => setBackendStandard(e.target.value)}
                placeholder="http://127.0.0.1:8001"
              />
            </div>
          </div>
        </div>
      )}

      <div className="tab-container">
        <button
          className={`tab-button ${activeTab === 'stream' ? 'active' : ''}`}
          onClick={() => setActiveTab('stream')}
        >
          CA API
        </button>

        <button
          className={`tab-button ${activeTab === 'comparison' ? 'active' : ''}`}
          onClick={() => setActiveTab('comparison')}
        >
          Comparison
        </button>
        <button
          className={`tab-button ${activeTab === 'manager' ? 'active' : ''}`}
          onClick={() => setActiveTab('manager')}
        >
          Agent Manager
        </button>
        <button
          className={`tab-button ${activeTab === 'tests' ? 'active' : ''}`}
          onClick={() => setActiveTab('tests')}
        >
          Test Runner
        </button>
      </div>

      {activeTab === 'stream' && (
        <div className="comparison-column" style={{ flex: 1, height: 0 }}>
          <div className="column-header">
            <div className="col-title">⚡ {activeAgentId || 'CA API Agent'}</div>
            <div className="col-controls">
              <select
                value={activeAgentId || ''}
                onChange={(e) => setActiveAgentId(e.target.value)}
                className="small-select"
              >
                <option value="">Default Agent</option>
                {agents.map(agent => {
                  const id = agent.name.split('/').pop();
                  return <option key={id} value={id}>{id}</option>;
                })}
              </select>
              <select
                value={backendStream}
                onChange={e => setBackendStream(e.target.value)}
                className="small-select"
              >
                <option value="http://127.0.0.1:8000">Port 8000</option>
                <option value="http://127.0.0.1:8001">Port 8001</option>
              </select>
              <button className="refresh-agents-btn" onClick={fetchAgents} title="Refresh Agents" style={{ background: 'none', border: 'none', cursor: 'pointer', fontSize: '14px' }}>🔄</button>
            </div>
          </div>
          {renderMessages(messagesStream, isLoadingStream, chatContainerRef, 'main')}
        </div>
      )}

      {activeTab === 'manager' && (
        <AgentManager
          backendUrl={backendStream}
        />
      )}
      {activeTab === 'tests' && (
        <TestManager
          backendBaseUrl={backendStream}
          activeAgentId={activeAgentId}
          agents={agents}
          setActiveAgentId={setActiveAgentId}
        />
      )}
      {activeTab === 'comparison' && (
        <div className="comparison-container">
          <div className="comparison-column">
            <div className="column-header">
              <div className="col-title">⚡ {compAgentLeft || 'Left Agent'}</div>
              <div className="col-controls">
                <select value={compAgentLeft} onChange={e => setCompAgentLeft(e.target.value)} className="small-select">
                  {agents.map(a => {
                    const id = a.name.split('/').pop();
                    return <option key={id} value={id}>{id}</option>;
                  })}
                </select>
                <select value={compBackendLeft} onChange={e => setCompBackendLeft(e.target.value)} className="small-select">
                  <option value="http://127.0.0.1:8000">Port 8000</option>
                  <option value="http://127.0.0.1:8001">Port 8001</option>
                </select>
              </div>
            </div>
            {renderMessages(messagesCompStream, isLoadingStream, compStreamRef, 'left')}
          </div>
          <div className="comparison-column">
            <div className="column-header">
              <div className="col-title">⚡ {compAgentRight || 'Right Agent'}</div>
              <div className="col-controls">
                <select value={compAgentRight} onChange={e => setCompAgentRight(e.target.value)} className="small-select">
                  {agents.map(a => {
                    const id = a.name.split('/').pop();
                    return <option key={id} value={id}>{id}</option>;
                  })}
                </select>
                <select value={compBackendRight} onChange={e => setCompBackendRight(e.target.value)} className="small-select">
                  <option value="http://127.0.0.1:8000">Port 8000</option>
                  <option value="http://127.0.0.1:8001">Port 8001</option>
                </select>
              </div>
            </div>
            {renderMessages(messagesCompStandard, isLoadingStandard, compStandardRef, 'right')}
          </div>
        </div>
      )}

      <div className="input-area">
        <form onSubmit={handleSubmit} className="input-form">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question..."
            disabled={isLoadingStream || isLoadingStandard}
            className="chat-input"
          />
          <select
            value={thinkingMode}
            onChange={(e) => setThinkingMode(e.target.value)}
            className="small-select"
            disabled={isLoadingStream || isLoadingStandard}
            style={{
              position: 'absolute',
              right: '110px',
              top: '12px',
              bottom: '12px',
              zIndex: 20,
              height: 'auto'
            }}
          >
            <option value="THINKING">Thinking</option>
            <option value="FAST">Fast</option>
          </select>
          <button type="submit" disabled={(isLoadingStream || isLoadingStandard) || !input.trim()} className="send-button">
            Send
          </button>
        </form>
      </div>
    </div>
  );
};


export default App;