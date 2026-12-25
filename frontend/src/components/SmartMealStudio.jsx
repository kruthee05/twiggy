import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Users, DollarSign, Clock, Flame, Utensils, CheckCircle, Sparkles } from 'lucide-react';
import { apiFetch, evalAuth, getAuthToken } from '../services/api';

const guestAvatars = ['🧑🏻', '👩🏽', '🧔🏾', '👩🏻‍🦱', '🧑🏿', '👩🏼'];
const seatAccents = ['#96E072', '#A594F9', '#FF8A5B', '#F7C873', '#75D9D2', '#FF9DC6'];

export const SmartMealStudio = ({ onAddToCart }) => {
  const [numPeople, setNumPeople] = useState(2);
  const [budget, setBudget] = useState(600);
  const [cuisine, setCuisine] = useState('South Indian');
  const [loading, setLoading] = useState(false);
  const [optimizedMeal, setOptimizedMeal] = useState(null);
  const guestLabel = `${numPeople} guest${numPeople === 1 ? '' : 's'}`;
  const guestsOnTop = Math.ceil(numPeople / 2);
  const seats = Array.from({ length: numPeople }, (_, index) => {
    const isTopRow = index < guestsOnTop;
    const rowIndex = isTopRow ? index : index - guestsOnTop;
    const rowSize = isTopRow ? guestsOnTop : Math.floor(numPeople / 2);

    return {
      index,
      left: `${((rowIndex + 1) / (rowSize + 1)) * 100}%`,
      top: isTopRow ? '15%' : '85%',
    };
  });

  const fetchOptimization = async () => {
    setLoading(true);
    try {
      if (!getAuthToken()) {
        await evalAuth();
      }
      const res = await apiFetch('/api/meal/optimize', {
        method: 'POST',
        body: JSON.stringify({
          num_people: numPeople,
          budget,
          cuisine
        })
      });

      setOptimizedMeal(res.success && res.meal ? res.meal : null);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOptimization();
  }, [numPeople, budget, cuisine]);

  return (
    <div className="w-full max-w-6xl mx-auto py-10 px-4">
      <div className="text-center mb-10">
        <span className="bg-[#96E072]/20 text-[#96E072] text-xs font-bold uppercase tracking-widest px-4 py-1.5 rounded-full border border-[#96E072]/30">
          Smart Meal Studio
        </span>
        <h2 className="text-3xl md:text-5xl font-black mt-3 mb-2">Let's Set The Virtual Dining Table 🍽️</h2>
        <p className="text-white/70">Interactive group meal arrangement powered by real-time backend optimization.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Controls Panel */}
        <div className="lg:col-span-4 bg-white/5 border border-white/10 p-6 rounded-3xl backdrop-blur-xl">
          <h3 className="font-bold text-lg mb-6 flex items-center gap-2">
            <Utensils className="w-5 h-5 text-[#96E072]" /> Table Settings
          </h3>

          {/* Number of People */}
          <div className="mb-6">
            <label className="text-sm font-semibold text-white/80 mb-2 flex justify-between">
              <span>Group Size</span>
              <span className="text-[#96E072] font-bold">{numPeople} guest{numPeople === 1 ? '' : 's'}</span>
            </label>
            <div className="flex items-center space-x-2">
              {[1, 2, 3, 4, 5, 6].map(num => (
                <button
                  key={num}
                  onClick={() => setNumPeople(num)}
                  aria-pressed={numPeople === num}
                  className={`flex-1 py-2 rounded-xl text-sm font-bold border transition-all ${
                    numPeople === num ? 'bg-[#96E072] text-black border-[#96E072]' : 'bg-white/5 border-white/10 text-white'
                  }`}
                >
                  {num}
                </button>
              ))}
            </div>
          </div>

          {/* Budget Slider */}
          <div className="mb-6">
            <label className="text-sm font-semibold text-white/80 mb-2 flex justify-between">
              <span>Budget Limit</span>
              <span className="text-[#96E072] font-bold">₹{budget}</span>
            </label>
            <input
              type="range"
              min="200"
              max="2000"
              step="50"
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
              className="w-full accent-[#96E072] bg-white/10 rounded-lg h-2"
            />
          </div>

          {/* Cuisine Picker */}
          <div className="mb-6">
            <label className="text-sm font-semibold text-white/80 mb-2 block">Cuisine Preference</label>
            <select
              value={cuisine}
              onChange={(e) => setCuisine(e.target.value)}
              className="w-full bg-[#1E1A34] border border-white/15 rounded-xl px-4 py-3 text-sm font-semibold text-white focus:outline-none focus:border-[#96E072]"
            >
              <option value="South Indian">South Indian</option>
              <option value="Chinese">Chinese</option>
              <option value="Biryani">Biryani</option>
              <option value="Healthy">Healthy</option>
              <option value="Desserts">Desserts</option>
            </select>
          </div>
        </div>

        {/* Virtual Dining Table Visualization */}
        <div className="lg:col-span-8 flex flex-col justify-center min-h-[450px] relative">

          <div className="flex justify-between items-center mb-6">
            <div className="flex items-center space-x-2">
              <Users className="w-5 h-5 text-[#96E072]" />
              <span className="font-bold text-lg text-white">{guestLabel} · {numPeople} place settings</span>
            </div>
            {optimizedMeal && (
              <span className="bg-[#96E072]/20 text-[#96E072] font-extrabold text-sm px-4 py-1.5 rounded-full border border-[#96E072]/30 shadow-[0_0_15px_rgba(150,224,114,0.2)]">
                Total ₹{optimizedMeal.total_amount} ({optimizedMeal.delivery_eta_minutes} mins)
              </span>
            )}
          </div>

          {/* The Physical Table Graphic */}
          <div
            aria-label={`Dining table arranged for ${guestLabel}`}
            className="w-full relative aspect-[16/10] sm:aspect-[2/1] bg-gradient-to-tr from-[#5a3a22] via-[#8c5a35] to-[#5a3a22] rounded-[120px] sm:rounded-[200px] border-[12px] border-[#3d2413] shadow-[0_30px_60px_rgba(0,0,0,0.6),inset_0_10px_30px_rgba(0,0,0,0.4)] flex flex-col items-center justify-center p-4 sm:p-8 overflow-hidden"
          >

            {/* Wood Grain / Texture Overlay */}
            <div className="absolute inset-0 opacity-20 pointer-events-none mix-blend-overlay bg-[url('data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI4IiBoZWlnaHQ9IjgiPgo8cmVjdCB3aWR0aD0iOCIgaGVpZ2h0PSI4IiBmaWxsPSIjZmZmIj48L3JlY3Q+CjxwYXRoIGQ9Ik0wIDBMOCA4Wk04IDBMMCA4WiIgc3Ryb2tlPSIjMDAwIiBzdHJva2Utd2lkdGg9IjEiPjwvcGF0aD4KPC9zdmc+')] [background-size:24px_24px]" />
            <div className="absolute inset-0 bg-gradient-to-b from-transparent to-black/40 pointer-events-none rounded-[180px]" />

            {seats.map(({ index, left, top }) => (
              <div
                key={`${numPeople}-${index}`}
                className="absolute z-20 -translate-x-1/2 -translate-y-1/2"
                style={{ left, top }}
                aria-label={`Guest ${index + 1} place setting`}
              >
                <motion.div
                  initial={{ scale: 0.65, opacity: 0, y: 8 }}
                  animate={{ scale: 1, opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.04, type: 'spring', stiffness: 220 }}
                  className="flex flex-col items-center gap-0.5"
                >
                  <div
                    className="relative flex h-10 w-10 sm:h-12 sm:w-12 items-center justify-center rounded-full border-2 bg-[#211b36]/95 shadow-lg ring-4 ring-black/10"
                    style={{ borderColor: seatAccents[index % seatAccents.length] }}
                  >
                    <span className="text-lg sm:text-xl" aria-hidden="true">{guestAvatars[index % guestAvatars.length]}</span>
                    <span
                      className="absolute -bottom-1 -right-1 flex h-4 w-4 items-center justify-center rounded-full bg-[#1E1A34] text-[8px] font-black text-white ring-1 ring-white/40"
                      style={{ boxShadow: `0 0 0 2px ${seatAccents[index % seatAccents.length]}` }}
                    >
                      {index + 1}
                    </span>
                  </div>
                  <span className="rounded-full bg-[#1E1A34]/90 px-1.5 py-0.5 text-[7px] font-extrabold uppercase tracking-wide text-white/90 ring-1 ring-white/15 sm:text-[8px]">
                    Guest {index + 1}
                  </span>
                </motion.div>
              </div>
            ))}

            {/* Plates Grid Arrangement */}
            <div className="z-10 w-full max-w-2xl px-8 sm:px-12">
              {loading ? (
                <div className="text-center py-16 text-white/80">
                  <Sparkles className="w-10 h-10 text-[#96E072] animate-spin mx-auto mb-4" />
                  <span className="font-bold text-lg">Setting up the table...</span>
                </div>
              ) : optimizedMeal ? (
                <div className="w-full">
                  <div className="flex flex-wrap justify-center gap-6 mb-2">
                    {optimizedMeal.items.map((item, idx) => (
                      <motion.div
                        key={idx}
                        initial={{ scale: 0.5, opacity: 0, y: -20 }}
                        animate={{ scale: 1, opacity: 1, y: 0 }}
                        transition={{ delay: idx * 0.1, type: "spring", stiffness: 200 }}
                        className="w-24 h-24 sm:w-32 sm:h-32 lg:w-36 lg:h-36 rounded-full bg-white shadow-[0_15px_35px_rgba(0,0,0,0.4),inset_0_-5px_15px_rgba(0,0,0,0.1)] relative flex flex-col items-center justify-center border-4 border-[#f0f0f0] group hover:scale-105 transition-transform"
                      >
                        {/* Inner Plate Details */}
                        <div className="absolute inset-2 rounded-full border border-gray-200/50" />
                        <div className="absolute inset-6 rounded-full bg-gray-50 shadow-inner" />

                        <div className="z-10 text-center px-2 sm:px-3 mt-1">
                          <div className="text-lg sm:text-2xl mb-0.5 sm:mb-1">🍽️</div>
                          <h4 className="font-extrabold text-[9px] sm:text-xs text-gray-800 leading-tight mb-1">{item.name}</h4>
                          <p className="text-[9px] sm:text-[10px] text-green-600 font-black tracking-wide">₹{item.item_total}</p>
                          {item.quantity > 1 && <span className="absolute top-2 right-2 bg-[#FF8A5B] text-white text-[10px] font-black w-6 h-6 rounded-full flex items-center justify-center shadow-md">x{item.quantity}</span>}
                        </div>
                      </motion.div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="text-center py-16 text-white/60 font-semibold">
                  No optimization combination found for these settings. Try expanding budget.
                </div>
              )}
            </div>
          </div>

          {/* Action Footer & Explanation below the table */}
          {optimizedMeal && (
            <div className="mt-8 flex flex-col sm:flex-row items-center justify-between gap-4">
               <div className="bg-[#2A2244] border border-white/10 p-4 rounded-2xl text-xs text-white/80 flex-1 shadow-lg max-w-lg">
                💡 <strong className="text-[#96E072]">Genie's Studio Note:</strong> {optimizedMeal.explanation}
              </div>
              <button
                onClick={() => {
                  optimizedMeal.items.forEach(i => onAddToCart(i.dish_id));
                }}
                className="bg-gradient-to-r from-[#A594F9] to-[#96E072] text-black font-extrabold px-8 py-4 rounded-full text-sm shadow-xl flex items-center gap-2 hover:scale-105 transition-all whitespace-nowrap"
              >
                <CheckCircle className="w-5 h-5 text-black" />
                Add All To Cart
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
