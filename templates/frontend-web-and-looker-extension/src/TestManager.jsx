import React, { useState, useEffect } from 'react';
import './App.css';

const TestManager = ({ backendBaseUrl, activeAgentId, agents = [], setActiveAgentId }) => {
    const [tests, setTests] = useState([]);
    const [running, setRunning] = useState(false);
    const [results, setResults] = useState({});
    const [loading, setLoading] = useState(true);

    // Test Creation/Editing State
    const [showForm, setShowForm] = useState(false);
    const [editingId, setEditingId] = useState(null);
    const [formTest, setFormTest] = useState({
        name: '',
        query: '',
        assertions: [{ type: 'gemini_eval', value: '', criteria: '' }]
    });

    const fetchTests = async () => {
        try {
            const resp = await fetch(`${backendBaseUrl}/tests`);
            if (resp.ok) {
                const data = await resp.json();
                setTests(data);
            }
        } catch (err) {
            console.error("Failed to fetch tests:", err);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchTests();
    }, [backendBaseUrl]);

    const handleSaveTest = async (e) => {
        e.preventDefault();
        const testId = editingId || Date.now().toString();
        try {
            const resp = await fetch(`${backendBaseUrl}/tests`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ ...formTest, id: testId })
            });
            if (resp.ok) {
                resetForm();
                fetchTests();
            }
        } catch (err) {
            console.error("Error saving test:", err);
        }
    };

    const handleDeleteTest = async (testId) => {
        if (!window.confirm("Are you sure you want to delete this test?")) return;
        try {
            const resp = await fetch(`${backendBaseUrl}/tests/${testId}`, { method: 'DELETE' });
            if (resp.ok) fetchTests();
        } catch (err) {
            console.error("Error deleting test:", err);
        }
    };

    const handleEditTest = (test) => {
        setFormTest({ ...test });
        setEditingId(test.id);
        setShowForm(true);
        window.scrollTo({ top: 0, behavior: 'smooth' });
    };

    const resetForm = () => {
        setShowForm(false);
        setEditingId(null);
        setFormTest({ name: '', query: '', assertions: [{ type: 'gemini_eval', value: '', criteria: '' }] });
    };

    const addAssertion = () => {
        setFormTest(prev => ({
            ...prev,
            assertions: [...prev.assertions, { type: 'sql_contains', value: '', criteria: '' }]
        }));
    };

    const updateAssertion = (index, field, val) => {
        const updated = [...formTest.assertions];
        // Special logic: sync value and criteria for visibility when switching types
        if (field === 'value') {
            updated[index].value = val;
            updated[index].criteria = val;
        } else if (field === 'criteria') {
            updated[index].criteria = val;
            updated[index].value = val;
        } else {
            updated[index][field] = val;
        }
        setFormTest(prev => ({ ...prev, assertions: updated }));
    };

    const removeAssertion = (index) => {
        setFormTest(prev => ({
            ...prev,
            assertions: prev.assertions.filter((_, i) => i !== index)
        }));
    };

    const runAllTests = async () => {
        if (!activeAgentId) {
            alert("Please select an agent first.");
            return;
        }
        setRunning(true);
        setResults({});
        try {
            const resp = await fetch(`${backendBaseUrl}/tests/run`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ agent_id: activeAgentId })
            });
            if (resp.ok) {
                const data = await resp.json();
                const resultsMap = {};
                data.forEach(res => {
                    resultsMap[res.test_id] = res;
                });
                setResults(resultsMap);
            }
        } catch (err) {
            console.error("Error running tests:", err);
        } finally {
            setRunning(false);
        }
    };

    const runSingleTest = async (testId) => {
        if (!activeAgentId) {
            alert("Please select an agent first.");
            return;
        }
        setResults(prev => ({ ...prev, [testId]: { status: 'running' } }));
        try {
            const resp = await fetch(`${backendBaseUrl}/tests/run`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ agent_id: activeAgentId, test_ids: [testId] })
            });
            if (resp.ok) {
                const data = await resp.json();
                setResults(prev => ({ ...prev, [testId]: data[0] }));
            }
        } catch (err) {
            console.error("Error running test:", err);
        }
    };

    if (loading) return <div className="loading-state">Loading tests...</div>;

    return (
        <div className="test-manager-container">
            <div className="manager-header">
                <h2>🧪 Agent Evaluation tests</h2>
                <div className="header-actions">
                    <div className="agent-selector-inline">
                        <label>Active Agent:</label>
                        <select
                            value={activeAgentId || ''}
                            onChange={(e) => setActiveAgentId(e.target.value)}
                            className="agent-pick-select"
                        >
                            <option value="" disabled>Select an agent...</option>
                            {agents.map(agent => {
                                const id = agent.name.split('/').pop();
                                return <option key={id} value={id}>{id}</option>;
                            })}
                        </select>
                    </div>
                    {!showForm && (
                        <button className="secondary-btn" onClick={() => setShowForm(true)}>+ New Test</button>
                    )}
                    <button
                        className="run-all-btn"
                        onClick={runAllTests}
                        disabled={running || !activeAgentId || tests.length === 0}
                    >
                        {running ? 'Running Suite...' : 'Run All Tests'}
                    </button>
                </div>
            </div>

            {showForm && (
                <form className="test-create-form animate-fade" onSubmit={handleSaveTest}>
                    <div className="form-group">
                        <label>Test Name</label>
                        <input
                            type="text"
                            placeholder="e.g., Booking Trend Accuracy"
                            value={formTest.name}
                            onChange={e => setFormTest({ ...formTest, name: e.target.value })}
                            required
                        />
                    </div>
                    <div className="form-group">
                        <label>User Query</label>
                        <textarea
                            placeholder="The question the agent will answer"
                            value={formTest.query}
                            onChange={e => setFormTest({ ...formTest, query: e.target.value })}
                            required
                        />
                    </div>

                    <div className="assertions-builder">
                        <div className="builder-header">
                            <label>Assertions</label>
                            <button type="button" className="add-btn-tiny" onClick={addAssertion}>+ Add Assertion</button>
                        </div>

                        {formTest.assertions.map((ass, idx) => (
                            <div key={idx} className="assertion-input-row">
                                <div className="assertion-type-select">
                                    <select
                                        value={ass.type}
                                        onChange={e => updateAssertion(idx, 'type', e.target.value)}
                                    >
                                        <option value="sql_contains">SQL Contains</option>
                                        <option value="min_rows">Min Rows</option>
                                        <option value="gemini_eval">Gemini Evaluation</option>
                                    </select>
                                </div>

                                <div className="assertion-val-input">
                                    <input
                                        type="text"
                                        placeholder={
                                            ass.type === 'gemini_eval' ? 'Criteria for success...' :
                                                ass.type === 'min_rows' ? 'Expected minimum rows...' : 'Keyword to find in SQL...'
                                        }
                                        value={ass.type === 'gemini_eval' ? ass.criteria : ass.value}
                                        onChange={e => updateAssertion(idx, ass.type === 'gemini_eval' ? 'criteria' : 'value', e.target.value)}
                                        required
                                    />
                                </div>

                                <button type="button" className="remove-btn-tiny" onClick={() => removeAssertion(idx)}>×</button>
                            </div>
                        ))}
                    </div>

                    <div className="form-actions">
                        <button type="button" className="secondary-btn" onClick={resetForm}>Cancel</button>
                        <button type="submit" className="primary-btn">
                            {editingId ? 'Update Test' : 'Save Test'}
                        </button>
                    </div>
                </form>
            )}

            <div className="test-list">
                {tests.length === 0 && <p className="empty-msg">No tests defined. Create one to get started.</p>}
                {tests.map(test => {
                    const result = results[test.id];
                    const isRunning = result?.status === 'running';
                    const hasResult = result && !isRunning;

                    return (
                        <div key={test.id} className={`test-card ${hasResult ? (result.passed ? 'passed' : 'failed') : ''}`}>
                            <div className="test-card-header">
                                <div className="test-info">
                                    <div className="test-badge">ID: {test.id}</div>
                                    <h3>{test.name}</h3>
                                    <code className="test-query">"{test.query}"</code>
                                </div>
                                <div className="test-actions">
                                    <button
                                        onClick={() => handleEditTest(test)}
                                        className="action-btn-pill secondary"
                                        disabled={running || isRunning}
                                    >
                                        Edit
                                    </button>
                                    <button
                                        onClick={() => handleDeleteTest(test.id)}
                                        className="action-btn-pill danger"
                                        disabled={running || isRunning}
                                    >
                                        Delete
                                    </button>
                                    <button
                                        onClick={() => runSingleTest(test.id)}
                                        disabled={running || isRunning}
                                        className="run-single-btn"
                                    >
                                        {isRunning ? '...' : 'Run'}
                                    </button>
                                </div>
                            </div>

                            {hasResult && (
                                <div className="test-result-details">
                                    <div className="metric-row">
                                        <span>Status: <strong className={result.passed ? 'text-pass' : 'text-fail'}>{result.passed ? 'PASS' : 'FAIL'}</strong></span>
                                        <span>Duration: {result.metrics?.duration}</span>
                                        <span>SQL Generated: {result.metrics?.sql_generated ? '✅' : '❌'}</span>
                                        <span>Rows: {result.metrics?.row_count}</span>
                                    </div>

                                    <div className="assertions-list">
                                        <h4>Assertion Breakdown:</h4>
                                        {result.assertions.map((a, i) => (
                                            <div key={i} className={`assertion-item ${a.passed ? 'pass' : 'fail'}`}>
                                                <span className="a-icon">{a.passed ? '✅' : '❌'}</span>
                                                <span className="a-type">{a.type}</span>
                                                <span className="a-details">{a.details}</span>
                                                {a.score !== undefined && <span className="a-score">Score: {a.score}/10</span>}
                                            </div>
                                        ))}
                                    </div>

                                    {result.error && (
                                        <div className="test-error">
                                            <strong>Execution Error:</strong> {result.error}
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>
                    );
                })}
            </div>
        </div>
    );
};

export default TestManager;
