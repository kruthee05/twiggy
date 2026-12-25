import React, { useState, useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import { Send, Sparkles, CheckCircle2, ChevronDown, ChevronUp, ShieldCheck, ShoppingCart, Utensils } from 'lucide-react';
import { GenieMascot } from '../components/GenieMascot';
import { AutoRecovery } from '../components/AutoRecovery';
import { sendChatMessageStream } from '../services/api';

const getRecommendationOptions = (traces = []) => {
  const options = [];
  const seen = new Set();

  for (const trace of traces) {
    if (trace.executed === false || trace.result?.error) continue;
    const result = trace.result || {};
    const restaurants = trace.tool === 'search_restaurants'
      ? result.results || []
      : trace.tool === 'get_menu' && result.dishes
        ? [result]
        : [];

    for (const restaurant of restaurants) {
      for (const dish of restaurant.dishes || []) {
        if (!dish.id || !dish.safety_verified || seen.has(dish.id)) continue;
        seen.add(dish.id);
        options.push({
          restaurant,
          dish,
          eta: dish.delivery_eta_minutes ?? restaurant.delivery_eta_minutes
        });
      }
    }
  }

  return options.slice(0, 6);
};

const getPreferenceChips = (traces = []) => {
  const searchTrace = [...traces].reverse().find(
    trace => trace.tool === 'search_restaurants' && trace.executed !== false
  );
  if (!searchTrace) return [];

  const constraints = searchTrace.result?.applied_constraints || searchTrace.arguments || {};
  const chips = [];
  if (constraints.city) chips.push(`City: ${constraints.city}`);
  if (constraints.diet) chips.push(`Diet: ${constraints.diet}`);
  if (constraints.cuisine) chips.push(`Cuisine: ${constraints.cuisine}`);
  if (constraints.excluded_allergens?.length) {
    chips.push(`Avoid: ${constraints.excluded_allergens.join(', ')}`);
  }
  if (searchTrace.conversation_budget != null) {
    chips.push(`Budget: ₹${searchTrace.conversation_budget} total`);
  } else if (constraints.max_dish_price != null) {
    chips.push(`Dish price ≤ ₹${constraints.max_dish_price}`);
  }
  if (constraints.max_eta_minutes != null) {
    chips.push(`ETA ≤ ${constraints.max_eta_minutes} min`);
  }
  if (constraints.min_spice_level != null) {
    chips.push(`Spice ≥ ${constraints.min_spice_level}/5`);
  } else if (constraints.max_spice_level != null) {
    chips.push(`Spice ≤ ${constraints.max_spice_level}/5`);
  } else if (constraints.spice_level != null) {
    chips.push(`Spice: ${constraints.spice_level}/5`);
  }
  return chips;
};

const summarizeToolCall = (trace) => {
  const args = trace.arguments || {};
  const details = [];
  if (args.query) details.push(`Query: ${args.query}`);
  if (args.cuisine) details.push(`Cuisine: ${args.cuisine}`);
  if (args.diet) details.push(`Diet: ${args.diet}`);
  if (args.max_price != null) details.push(`Dish price cap: ₹${args.max_price}`);
  if (args.max_eta_minutes != null) details.push(`ETA cap: ${args.max_eta_minutes} min`);

  if (trace.tool === 'search_restaurants') {
    const count = trace.result?.count ?? trace.result?.results?.length;
    if (count != null) details.push(`${count} matching restaurant(s)`);
  } else if (trace.tool === 'get_menu') {
    details.push(`${trace.result?.dishes?.length || 0} matching dish(es)`);
  } else if (trace.tool === 'optimize_meal') {
    details.push(trace.result?.success ? 'Meal optimized' : 'No feasible meal');
  }
  return details;
};

export const GenieChatPage = ({ initialPrompt = '', onOpenCart, onCartUpdated }) => {
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      content: "What's cooking in your head? Tell me your food craving, diet rules, or budget wish!",
      tool_traces: []
    }
  ]);
  const [input, setInput] = useState(initialPrompt);
  const [loading, setLoading] = useState(false);
  const [expandedTrace, setExpandedTrace] = useState(null);
  const [cartFeedback, setCartFeedback] = useState('');
  const [conversationId, setConversationId] = useState(null);
  const messagesEndRef = useRef(null);
  const initialPromptSentRef = useRef(false);
  const sendingRef = useRef(false);

  useEffect(() => {
    if (initialPrompt && !initialPromptSentRef.current) {
      initialPromptSentRef.current = true;
      handleSend(initialPrompt);
    }
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const handleSend = async (textToSend = input) => {
    if (typeof textToSend !== 'string' || !textToSend.trim() || sendingRef.current) return;

    sendingRef.current = true;
    const userMsg = { id: Date.now().toString(), role: 'user', content: textToSend };
    const assistantId = (Date.now() + 1).toString();
    setMessages(prev => [
      ...prev,
      userMsg,
      { id: assistantId, role: 'assistant', content: '', tool_traces: [] }
    ]);
    setInput('');
    setLoading(true);
    setCartFeedback('');
    let cartWasUpdated = false;

    try {
      const res = await sendChatMessageStream(textToSend, conversationId, event => {
        if (event.type === 'token' || event.type === 'replace') {
          setMessages(prev => prev.map(msg => msg.id === assistantId
            ? { ...msg, content: event.type === 'replace' ? event.text : msg.content + event.text }
            : msg));
        } else if (event.type === 'agent_status') {
          setMessages(prev => prev.map(msg => msg.id === assistantId
            ? { ...msg, agent_mode: event.mode }
            : msg));
        } else if (event.type === 'tool_call') {
          setMessages(prev => prev.map(msg => msg.id === assistantId
            ? { ...msg, tool_traces: [...msg.tool_traces, event] }
            : msg));
        } else if (event.type === 'complete') {
          cartWasUpdated = (event.tool_traces || []).some(
            trace => trace.tool === 'add_to_cart'
              && trace.executed !== false
              && !trace.result?.error
          );
          setMessages(prev => prev.map(msg => msg.id === assistantId
            ? {
                ...msg,
                agent_mode: event.agent_mode,
                llm_provider: event.llm_provider,
                actual_model: event.actual_model,
                llm_usage: event.llm_usage,
                tool_traces: event.tool_traces || msg.tool_traces
              }
            : msg));
        }
      });
      setConversationId(res.conversation_id);
      if (cartWasUpdated) {
        await onCartUpdated?.();
        onOpenCart?.();
        setCartFeedback('Cart updated from a verified MCP action.');
      }
    } catch (err) {
      setMessages(prev => prev.map(msg => msg.id === assistantId
        ? { ...msg, content: `Error: ${err.message || 'Could not communicate with Genie AI backend.'}` }
        : msg));
    } finally {
      sendingRef.current = false;
      setLoading(false);
    }
  };

  const handleConfirmOrder = () => handleSend("Yes, place the order now!");

  const renderFormattedText = (text) => {
    if (!text) return null;
    const parts = text.split(/(\*\*.*?\*\*|`.*?`)/g);
    return parts.map((part, i) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return <strong key={i} className="font-bold text-white drop-shadow-md">{part.slice(2, -2)}</strong>;
      }
      if (part.startsWith('`') && part.endsWith('`')) {
        return <code key={i} className="bg-black/30 px-1.5 py-0.5 rounded text-[#96E072] text-xs font-mono">{part.slice(1, -1)}</code>;
      }
      return <span key={i}>{part}</span>;
    });
  };

  return (
    <div className="w-full max-w-4xl mx-auto min-h-[85vh] flex flex-col justify-between py-6 px-4">
      {/* Header */}
      <div className="flex items-center space-x-3 mb-6 pb-4 border-b border-white/10">
        <GenieMascot state={loading ? 'searching' : 'idle'} size="sm" />
        <div>
          <h2 className="font-extrabold text-lg flex items-center gap-1.5">
            Genie AI Concierge
          </h2>
          <p className="text-xs text-white/60">Multi-turn constraint aware agent with explicit order preview</p>
        </div>
      </div>

      {/* Messages Column */}
      <div className="flex-1 space-y-6 overflow-y-auto mb-20 pr-2 custom-scrollbar">
        {messages.map((msg) => (
          <motion.div
            key={msg.id}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
          >
            <div
              className={`max-w-2xl p-5 rounded-3xl backdrop-blur-md shadow-xl border text-sm leading-relaxed ${
                msg.role === 'user'
                  ? 'bg-gradient-to-r from-[#A594F9] to-[#735DA5] text-white border-white/20 rounded-br-none'
                  : 'bg-[#2A2244] border-white/10 text-white rounded-bl-none'
              }`}
            >
              <div className="whitespace-pre-line">{renderFormattedText(msg.content)}</div>

              {msg.role === 'assistant' && getPreferenceChips(msg.tool_traces).length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5" aria-label="Understood preferences">
                  {getPreferenceChips(msg.tool_traces).map((chip, index) => (
                    <span key={`${chip}-${index}`} className="rounded-full bg-[#96E072]/10 border border-[#96E072]/20 px-2.5 py-1 text-[10px] text-[#c7f3b3]">
                      {chip}
                    </span>
                  ))}
                </div>
              )}

              {msg.role === 'assistant' && getRecommendationOptions(msg.tool_traces).length > 0 && (
                <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {getRecommendationOptions(msg.tool_traces).map(({ restaurant, dish, eta }) => (
                    <div key={dish.id} className="rounded-2xl border border-white/10 bg-black/15 p-4">
                      <div className="flex items-start gap-3">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#A594F9]/15 text-[#A594F9]">
                          <Utensils className="h-5 w-5" aria-hidden="true" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <h3 className="font-bold text-white">{dish.name}</h3>
                          <p className="text-xs text-white/60">{restaurant.name} · {restaurant.city}</p>
                        </div>
                        <span className="font-bold text-[#96E072]">₹{dish.price}</span>
                      </div>
                      <div className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] text-white/70">
                        <span>Restaurant rating: {restaurant.rating ?? 'Not listed'}</span>
                        <span>Dish rating: {dish.rating ?? 'Not listed'}</span>
                        <span>Diet: {dish.veg_type || 'Not listed'}{dish.jain_friendly ? ' · Jain-friendly' : ''}</span>
                        <span>Spice: {dish.spice_level ?? 'Not listed'}/5</span>
                        <span>ETA: {eta != null ? `${eta} min` : 'Not listed'}</span>
                        <span>Allergens: {dish.allergens?.length ? dish.allergens.join(', ') : 'None listed'}</span>
                      </div>
                      {dish.safety_verified && (
                        <div className="mt-2 flex items-center gap-1 text-[10px] text-[#96E072]">
                          <ShieldCheck className="h-3.5 w-3.5" />
                          Backend diet and allergen checks passed
                        </div>
                      )}
                      <button
                        type="button"
                        onClick={() => handleSend(`Add dish ${dish.id} to my cart.`)}
                        disabled={loading}
                        className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl bg-[#96E072] px-3 py-2 text-xs font-extrabold text-black transition hover:brightness-110 disabled:opacity-50"
                      >
                        <ShoppingCart className="h-4 w-4" />
                        Add to cart
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {msg.role === 'assistant' && msg.tool_traces?.some(trace => trace.tool === 'suggest_alternatives') && (
                <AutoRecovery
                  recoveryData={[...msg.tool_traces].reverse().find(trace => trace.tool === 'suggest_alternatives')?.result}
                  onSelectBranch={branch => handleSend(
                    `Add dish ${branch.dish_id} to my cart. I approve this alternative.`
                  )}
                />
              )}

              {msg.role === 'assistant' && msg.agent_mode && (
                <div className="mt-3 text-[10px] uppercase tracking-wider text-white/50">
                  {msg.agent_mode === 'llm'
                    ? `Live LLM${msg.actual_model ? ` · ${msg.actual_model}` : ''}`
                    : msg.agent_mode === 'local_fallback' ? 'Local fallback' : 'Deterministic agent'}
                </div>
              )}

              {msg.role === 'assistant' && msg.tool_traces?.length > 0 && (
                <div className="mt-3">
                  <button
                    type="button"
                    aria-expanded={expandedTrace === msg.id}
                    onClick={() => setExpandedTrace(expandedTrace === msg.id ? null : msg.id)}
                    className="flex items-center gap-1 rounded-full bg-black/20 px-2.5 py-1.5 text-[10px] text-white/60 hover:text-white"
                  >
                    {expandedTrace === msg.id ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                    MCP activity · {msg.tool_traces.length} call(s)
                  </button>
                  {expandedTrace === msg.id && (
                    <div className="mt-2 space-y-2">
                      {msg.tool_traces.map((trace, traceIndex) => {
                        const state = trace.executed === false
                          ? 'Blocked by policy'
                          : trace.result?.error ? 'Failed' : 'Completed';
                        return (
                          <div key={`${trace.tool}-${traceIndex}`} className="rounded-xl bg-black/15 px-3 py-2 text-[10px] text-white/70">
                            <div className="flex justify-between gap-2">
                              <span className="font-bold text-white">{trace.tool}</span>
                              <span>{state}{trace.duration_ms != null ? ` · ${trace.duration_ms} ms` : ''}</span>
                            </div>
                            {summarizeToolCall(trace).length > 0 && (
                              <p className="mt-1">{summarizeToolCall(trace).join(' · ')}</p>
                            )}
                            {trace.result?.error && (
                              <p className="mt-1 text-[#FF8A5B]">{String(trace.result.error)}</p>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}

              {/* Confirm Action Button if Preview Triggered */}
              {msg.content.includes("Confirmation ID") && (
                <div className="mt-4 pt-3 border-t border-white/10 flex justify-end">
                  <button
                    onClick={handleConfirmOrder}
                    className="bg-[#96E072] text-black font-extrabold text-xs px-5 py-2.5 rounded-full shadow-lg flex items-center gap-1.5 hover:scale-105 transition-all"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    Confirm & Place Order Now
                  </button>
                </div>
              )}
            </div>
          </motion.div>
        ))}

        {loading && (
          <div className="flex items-center space-x-2 text-white/50 text-xs py-2">
            <Sparkles className="w-4 h-4 text-[#96E072] animate-spin" />
            <span>Genie is searching restaurants & running MCP guardrails...</span>
          </div>
        )}
        {cartFeedback && <p className="text-center text-xs text-[#96E072]">{cartFeedback}</p>}

        <div ref={messagesEndRef} />
      </div>

      {/* Floating Bottom Composer */}
      <div className="fixed bottom-4 left-4 right-4 max-w-4xl mx-auto z-40">
        <div className="bg-[#2A2244]/90 backdrop-blur-xl border border-white/15 rounded-full p-2 flex items-center shadow-2xl">
          <input
            type="text"
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleSend()}
            placeholder="Order something spicy under 300, no peanuts..."
            className="flex-1 bg-transparent px-4 text-sm text-white placeholder-white/40 focus:outline-none"
          />
          <button
            onClick={() => handleSend()}
            disabled={loading || !input.trim()}
            className="bg-gradient-to-r from-[#A594F9] to-[#96E072] text-black p-3 rounded-full hover:scale-105 disabled:opacity-50 transition-all"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};
