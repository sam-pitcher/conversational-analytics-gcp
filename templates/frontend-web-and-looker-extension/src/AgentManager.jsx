import React, { useState, useEffect } from 'react';

const AgentManager = ({ backendUrl }) => {
    const [agents, setAgents] = useState([]);
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState(null);

    // Form State
    const [isFormOpen, setIsFormOpen] = useState(false);
    const [isEditing, setIsEditing] = useState(false);
    const [formData, setFormData] = useState({
        agent_id: '',
        description: '',
        system_instruction: 'Help the user in analyzing their data',
        source_type: 'bq', // 'bq' or 'looker'
        bq_tables: [{ projectId: '', datasetId: '', tableId: '' }],
        looker_uri: '',
        looker_model: '',
        looker_explore: '',
        python_enabled: true
    });

    const fetchAgents = async () => {
        setIsLoading(true);
        try {
            const response = await fetch(`${backendUrl}/agents`);
            if (response.ok) {
                const data = await response.json();
                setAgents(data);
            } else {
                setError('Failed to fetch agents');
            }
        } catch (err) {
            setError('Connection error');
        } finally {
            setIsLoading(false);
        }
    };

    useEffect(() => {
        fetchAgents();
    }, [backendUrl]);

    const resetForm = () => {
        setFormData({
            agent_id: '',
            description: '',
            system_instruction: 'Help the user in analyzing their data',
            source_type: 'bq',
            bq_tables: [{ projectId: '', datasetId: '', tableId: '' }],
            looker_uri: '',
            looker_model: '',
            looker_explore: '',
            python_enabled: true
        });
        setIsEditing(false);
        setIsFormOpen(false);
    };

    const handleEditClick = (agent, e) => {
        e.stopPropagation(); // Don't activate the agent when clicking edit

        const id = agent.name.split('/').pop();
        // CA API returns camelCase
        const agentData = agent.dataAnalyticsAgent || agent.data_analytics_agent || {};
        const context = agentData.publishedContext || agentData.published_context || {};
        const sources = context.datasourceReferences || context.datasource_references || {};

        const bq_refs = sources.bq?.tableReferences || sources.bq?.table_references || [{ projectId: '', datasetId: '', tableId: '' }];
        const looker = sources.looker?.exploreReferences?.[0] || sources.looker?.explore_references?.[0] || {};

        setFormData({
            agent_id: id,
            description: agent.description || '',
            system_instruction: context.systemInstruction || context.system_instruction || 'Help the user in analyzing their data',
            source_type: sources.looker ? 'looker' : 'bq',
            bq_tables: bq_refs.map(ref => ({
                projectId: ref.projectId || ref.project_id || '',
                datasetId: ref.datasetId || ref.dataset_id || '',
                tableId: ref.tableId || ref.table_id || ''
            })),
            looker_uri: looker.lookerInstanceUri || looker.looker_instance_uri || '',
            looker_model: looker.lookmlModel || looker.lookml_model || '',
            looker_explore: looker.explore || '',
            python_enabled: context.options?.analysis?.python?.enabled ?? true
        });

        setIsEditing(true);
        setIsFormOpen(true);
    };

    const normalizeUrl = (url) => {
        if (!url) return '';
        const trimmedUrl = url.trim();
        if (!trimmedUrl.startsWith('http://') && !trimmedUrl.startsWith('https://')) {
            return `https://${trimmedUrl}`;
        }
        return trimmedUrl;
    };

    const handleSubmit = async (e) => {
        e.preventDefault();

        // Basic Validation
        if (!formData.agent_id) {
            setError("Agent ID is required");
            return;
        }

        setIsLoading(true);
        setError(null);

        const bigquery_data_sources = formData.bq_tables.some(t => t.tableId) ? {
            "bq": {
                "tableReferences": formData.bq_tables
                    .filter(t => t.projectId && t.datasetId && t.tableId)
                    .map(t => ({
                        "projectId": t.projectId,
                        "datasetId": t.datasetId,
                        "tableId": t.tableId
                    }))
            }
        } : null;

        const looker_data_source = formData.looker_explore ? {
            "looker": {
                "exploreReferences": [
                    {
                        "lookerInstanceUri": normalizeUrl(formData.looker_uri),
                        "lookmlModel": formData.looker_model,
                        "explore": formData.looker_explore
                    }
                ]
            }
        } : null;

        const payload = {
            agent_id: formData.agent_id,
            description: formData.description,
            system_instruction: formData.system_instruction,
            bigquery_data_sources: formData.source_type === 'bq' ? bigquery_data_sources : null,
            looker_data_source: formData.source_type === 'looker' ? looker_data_source : null,
            python_enabled: formData.python_enabled
        };

        try {
            const url = isEditing
                ? `${backendUrl}/agents/${formData.agent_id}`
                : `${backendUrl}/agents`;

            const method = isEditing ? 'PATCH' : 'POST';

            const response = await fetch(url, {
                method: method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (response.ok) {
                resetForm();
                fetchAgents();
            } else {
                const data = await response.json();
                setError(data.detail || `Failed to ${isEditing ? 'update' : 'create'} agent`);
            }
        } catch (err) {
            setError('Connection error');
        } finally {
            setIsLoading(false);
        }
    };

    const handleDeleteClick = async (agent, e) => {
        e.stopPropagation();
        const id = agent.name.split('/').pop();

        if (window.confirm(`Are you sure you want to delete the agent "${id}"? This will soft-delete the agent.`)) {
            setIsLoading(true);
            try {
                const response = await fetch(`${backendUrl}/agents/${id}`, {
                    method: 'DELETE',
                });

                if (response.ok) {
                    fetchAgents();
                } else {
                    const data = await response.json();
                    setError(data.detail || 'Failed to delete agent');
                }
            } catch (err) {
                setError('Connection error');
            } finally {
                setIsLoading(false);
            }
        }
    };

    return (
        <div className="agent-manager">
            <div className="manager-header">
                <div className="header-info">
                    <h2>Agent Manager</h2>
                    <p className="subtitle">Manage and configure your data analysis agents</p>
                </div>
                <button
                    onClick={() => setIsFormOpen(true)}
                    className="primary-btn"
                >
                    + Create New Agent
                </button>
            </div>

            {error && <div className="error-banner">{error}</div>}

            {isFormOpen && (
                <div className="modal-overlay" onClick={resetForm}>
                    <div className="modal-container" onClick={e => e.stopPropagation()}>
                        <form onSubmit={handleSubmit} className="agent-form-container">
                            <div className="form-header">
                                <div className="header-text">
                                    <h3>{isEditing ? `Edit Agent: ${formData.agent_id}` : 'Create New Data Agent'}</h3>
                                    <p>Configure agent identity and data source connections</p>
                                </div>
                                <button type="button" className="close-modal-btn" onClick={resetForm}>&times;</button>
                            </div>

                            <div className="form-grid">
                                <section className="form-section">
                                    <h4>1. Core Identity</h4>
                                    <div className="form-group">
                                        <label>Agent ID</label>
                                        <input
                                            value={formData.agent_id}
                                            onChange={e => setFormData({ ...formData, agent_id: e.target.value })}
                                            placeholder="e.g. sales_analyzer"
                                            required
                                            disabled={isEditing}
                                        />
                                    </div>
                                    <div className="form-group">
                                        <label>Description</label>
                                        <input
                                            value={formData.description}
                                            onChange={e => setFormData({ ...formData, description: e.target.value })}
                                            placeholder="Briefly describe what this agent specializes in"
                                        />
                                    </div>
                                    <div className="form-group full">
                                        <label>System Instruction</label>
                                        <textarea
                                            value={formData.system_instruction}
                                            onChange={e => setFormData({ ...formData, system_instruction: e.target.value })}
                                            placeholder="Provide detailed instructions on how the agent should behave..."
                                        />
                                    </div>
                                    <div className="form-group checkbox-group">
                                        <label className="checkbox-label">
                                            <input
                                                type="checkbox"
                                                checked={formData.python_enabled}
                                                onChange={e => setFormData({ ...formData, python_enabled: e.target.checked })}
                                            />
                                            <span>Python Execution Enabled</span>
                                        </label>
                                        <p className="field-hint">Allows the agent to write and execute Python code for complex analysis</p>
                                    </div>
                                </section>

                                <section className="form-section">
                                    <h4>2. Data Source Type</h4>
                                    <p className="section-hint">Select the primary data platform for this agent</p>
                                    <div className="source-type-switcher">
                                        <button
                                            type="button"
                                            className={`source-chip ${formData.source_type === 'bq' ? 'active' : ''}`}
                                            onClick={() => setFormData({ ...formData, source_type: 'bq' })}
                                        >
                                            <span className="icon">📊</span> BigQuery
                                        </button>
                                        <button
                                            type="button"
                                            className={`source-chip ${formData.source_type === 'looker' ? 'active' : ''}`}
                                            onClick={() => setFormData({ ...formData, source_type: 'looker' })}
                                        >
                                            <span className="icon">👁️</span> Looker
                                        </button>
                                    </div>
                                </section>

                                <section className="form-section connection-section">
                                    <h4>3. Connection Settings</h4>
                                    {formData.source_type === 'bq' ? (
                                        <div className="animate-fade">
                                            <div className="bq-tables-container">
                                                {formData.bq_tables.map((table, index) => (
                                                    <div key={index} className="bq-table-entry card">
                                                        <div className="table-entry-header">
                                                            <h5>Table #{index + 1}</h5>
                                                            {formData.bq_tables.length > 1 && (
                                                                <button
                                                                    type="button"
                                                                    className="text-btn danger"
                                                                    onClick={() => {
                                                                        const newTables = [...formData.bq_tables];
                                                                        newTables.splice(index, 1);
                                                                        setFormData({ ...formData, bq_tables: newTables });
                                                                    }}
                                                                >
                                                                    Remove
                                                                </button>
                                                            )}
                                                        </div>
                                                        <div className="table-grid">
                                                            <div className="form-group">
                                                                <label>Project ID</label>
                                                                <input
                                                                    placeholder="GCP Project"
                                                                    value={table.projectId}
                                                                    onChange={e => {
                                                                        const newTables = [...formData.bq_tables];
                                                                        newTables[index].projectId = e.target.value;
                                                                        setFormData({ ...formData, bq_tables: newTables });
                                                                    }}
                                                                />
                                                            </div>
                                                            <div className="form-group">
                                                                <label>Dataset ID</label>
                                                                <input
                                                                    placeholder="Dataset"
                                                                    value={table.datasetId}
                                                                    onChange={e => {
                                                                        const newTables = [...formData.bq_tables];
                                                                        newTables[index].datasetId = e.target.value;
                                                                        setFormData({ ...formData, bq_tables: newTables });
                                                                    }}
                                                                />
                                                            </div>
                                                            <div className="form-group">
                                                                <label>Table ID</label>
                                                                <input
                                                                    placeholder="Table"
                                                                    value={table.tableId}
                                                                    onChange={e => {
                                                                        const newTables = [...formData.bq_tables];
                                                                        newTables[index].tableId = e.target.value;
                                                                        setFormData({ ...formData, bq_tables: newTables });
                                                                    }}
                                                                />
                                                            </div>
                                                        </div>
                                                    </div>
                                                ))}
                                                <button
                                                    type="button"
                                                    className="secondary-btn add-table-btn"
                                                    onClick={() => setFormData({
                                                        ...formData,
                                                        bq_tables: [...formData.bq_tables, { projectId: '', datasetId: '', tableId: '' }]
                                                    })}
                                                >
                                                    + Add Another Table
                                                </button>
                                            </div>
                                        </div>
                                    ) : (
                                        <div className="animate-fade">
                                            <div className="form-group">
                                                <label>Instance URI</label>
                                                <input placeholder="https://your-company.looker.com" value={formData.looker_uri} onChange={e => setFormData({ ...formData, looker_uri: e.target.value })} />
                                            </div>
                                            <div className="form-group">
                                                <label>Model</label>
                                                <input placeholder="LookML Model Name" value={formData.looker_model} onChange={e => setFormData({ ...formData, looker_model: e.target.value })} />
                                            </div>
                                            <div className="form-group">
                                                <label>Explore</label>
                                                <input placeholder="Explore Name" value={formData.looker_explore} onChange={e => setFormData({ ...formData, looker_explore: e.target.value })} />
                                            </div>
                                        </div>
                                    )}
                                </section>
                            </div>

                            <div className="form-actions">
                                <button type="button" className="secondary-btn" onClick={resetForm}>Cancel</button>
                                <button type="submit" className="submit-btn" disabled={isLoading}>
                                    {isLoading ? (isEditing ? 'Updating...' : 'Creating...') : (isEditing ? 'Save Changes' : 'Create Agent')}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}

            <div className="agent-list-section">
                <div className="list-header">
                    <h3>Your Agents</h3>
                    {isLoading && !isFormOpen && <div className="mini-spinner"></div>}
                </div>

                {isLoading && !isFormOpen && agents.length === 0 ? (
                    <div className="loading-state">
                        <div className="spinner"></div>
                        <p>Fetching agents...</p>
                    </div>
                ) : agents.length === 0 ? (
                    <div className="empty-state">
                        <div className="empty-icon">🤖</div>
                        <p>No agents found. Start by creating a new data agent.</p>
                    </div>
                ) : (
                    <div className="agent-table-container">
                        <table className="agent-table">
                            <thead>
                                <tr>
                                    <th>Agent Name</th>
                                    <th>Description</th>
                                    <th>Data Sources</th>
                                    <th className="text-right">Actions</th>
                                </tr>
                            </thead>
                            <tbody>
                                {agents.map(agent => {
                                    const id = agent.name.split('/').pop();
                                    const agentData = agent.dataAnalyticsAgent || agent.data_analytics_agent || {};
                                    const context = agentData.publishedContext || agentData.published_context || {};
                                    const sources = context.datasourceReferences || context.datasource_references || {};
                                    const hasBQ = !!sources.bq;
                                    const hasLooker = !!sources.looker;

                                    return (
                                        <tr key={agent.name}>
                                            <td className="name-cell">
                                                <span className="agent-id-text">{id}</span>
                                            </td>
                                            <td className="desc-cell">
                                                <div className="truncate-text">{agent.description || 'No description'}</div>
                                            </td>
                                            <td className="source-cell">
                                                <div className="source-badges">
                                                    {hasBQ && <span className="source-badge bq">BQ</span>}
                                                    {hasLooker && <span className="source-badge looker">Looker</span>}
                                                    {!hasBQ && !hasLooker && <span className="source-badge none">-</span>}
                                                </div>
                                            </td>
                                            <td className="actions-cell">
                                                <div className="actions-flex-container">
                                                    <button
                                                        className="action-btn-pill secondary"
                                                        onClick={(e) => handleEditClick(agent, e)}
                                                        title="Modify Agent"
                                                    >
                                                        Modify
                                                    </button>
                                                    <button
                                                        className="action-btn-pill danger"
                                                        onClick={(e) => handleDeleteClick(agent, e)}
                                                        title="Delete Agent"
                                                    >
                                                        Delete
                                                    </button>
                                                </div>
                                            </td>
                                        </tr>
                                    );
                                })}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
};

export default AgentManager;
