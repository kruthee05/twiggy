import React, { useState, useEffect } from 'react';
import { ShieldAlert, Terminal, RefreshCw } from 'lucide-react';
import { getSecurityEventsApi, getMcpToolsApi } from '../services/api';

export const GenieLab = () => {
  const [securityEvents, setSecurityEvents] = useState([]);
  const [mcpTools, setMcpTools] = useState([]);
  const [eventsError, setEventsError] = useState('');
  const [mcpError, setMcpError] = useState('');
  const [loading, setLoading] = useState(false);
  const [hasChecked, setHasChecked] = useState(false);

  useEffect(() => {
    loadLabData();
  }, []);

  const loadLabData = async () => {
    setLoading(true);
    setEventsError('');
    setMcpError('');
    const [eventsResult, toolsResult] = await Promise.allSettled([
      getSecurityEventsApi(),
      getMcpToolsApi()
    ]);
    if (eventsResult.status === 'fulfilled') {
      setSecurityEvents(eventsResult.value || []);
    } else {
      setSecurityEvents([]);
      setEventsError(eventsResult.reason.message || 'Security events could not be loaded.');
    }
    if (toolsResult.status === 'fulfilled') {
      setMcpTools(toolsResult.value || []);
    } else {
      setMcpTools([]);
      setMcpError(toolsResult.reason.message || 'MCP tools could not be loaded.');
    }
    setHasChecked(true);
    setLoading(false);
  };

  return (
    <div className="w-full max-w-6xl mx-auto py-10 px-4">
      <div className="text-center mb-10">
        <span className="bg-[#A594F9]/20 text-[#A594F9] text-xs font-bold uppercase tracking-widest px-4 py-1.5 rounded-full border border-[#A594F9]/30">
          Developer & Security Console
        </span>
        <h2 className="text-3xl md:text-5xl font-black mt-3 mb-2">Genie Lab 🧪</h2>
        <p className="text-white/70">Live MCP Protocol Inspector, Prompt Injection Monitor & Evaluation Analytics</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Remote MCP Server Console */}
        <div className="lg:col-span-6 bg-[#2A2244] border border-white/10 p-6 rounded-3xl">
          <div className="flex justify-between items-center mb-6">
            <h3 className="font-bold text-lg flex items-center gap-2">
              <Terminal className="w-5 h-5 text-[#96E072]" /> Remote MCP Server (/mcp)
            </h3>
            <button onClick={loadLabData} disabled={loading} className="bg-white/10 hover:bg-white/20 text-xs font-bold px-3 py-1 rounded-full border border-white/20 flex items-center gap-2 disabled:opacity-50">
              <RefreshCw className={`w-3 h-3 ${loading ? 'animate-spin' : ''}`} />
              {loading ? 'Checking…' : !hasChecked ? 'Not checked' : mcpError ? 'Unavailable' : 'Connected'}
            </button>
          </div>

          {mcpError && <p role="alert" className="mb-3 text-sm text-red-300">MCP tools unavailable: {mcpError}</p>}
          <div className="space-y-4 max-h-[400px] overflow-y-auto custom-scrollbar pr-2">
            {mcpTools.map((t, idx) => (
              <div key={idx} className="bg-white/5 border border-white/10 p-4 rounded-2xl">
                <div className="font-bold text-sm text-[#96E072]">{t.name}</div>
                <div className="text-xs text-white/70 mt-1">{t.description}</div>
              </div>
            ))}
            {!mcpTools.length && !mcpError && !loading && (
              <p className="text-center py-8 text-white/50 text-sm">No tools were returned by the MCP server.</p>
            )}
          </div>
        </div>

        {/* Security & Injection Monitor */}
        <div className="lg:col-span-6 bg-[#2A2244] border border-white/10 p-6 rounded-3xl">
          <div className="flex justify-between items-center mb-6">
            <h3 className="font-bold text-lg flex items-center gap-2">
              <ShieldAlert className="w-5 h-5 text-[#FF8A5B]" /> Security & Injection Monitor
            </h3>
            <span className="bg-[#FF8A5B]/20 text-[#FF8A5B] text-xs font-bold px-3 py-1 rounded-full border border-[#FF8A5B]/30">
              {securityEvents.length} Event(s)
            </span>
          </div>

          <div className="space-y-3 max-h-[400px] overflow-y-auto custom-scrollbar pr-2">
            {securityEvents.length > 0 ? (
              securityEvents.map((e, idx) => (
                <div key={idx} className="bg-white/5 border border-red-500/30 p-4 rounded-2xl">
                  <div className="flex justify-between items-center mb-1">
                    <span className="text-xs font-bold text-[#FF8A5B]">{e.event_type}</span>
                    <span className="text-[10px] text-white/40">{new Date(e.timestamp).toLocaleTimeString()}</span>
                  </div>
                  <div className="text-xs font-semibold text-white/90">{e.description}</div>
                </div>
              ))
            ) : (
              <div className="text-center py-12 text-white/50 text-sm">
                {eventsError ? (
                  <span role="alert" className="text-red-300">Security events unavailable: {eventsError}</span>
                ) : (
                  'No security events have been recorded for this account.'
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
