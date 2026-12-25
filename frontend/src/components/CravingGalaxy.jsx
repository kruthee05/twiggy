import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { GenieMascot } from './GenieMascot';
import { Sparkles, ArrowRight } from 'lucide-react';

const CRAVING_MOODS = [
  { id: 'spicy', label: 'Spicy 🔥', color: 'from-red-500 to-orange-500' },
  { id: 'comfort', label: 'Comfort Food 🍲', color: 'from-amber-500 to-yellow-500' },
  { id: 'sweet', label: 'Sweet Tooth 🍰', color: 'from-pink-500 to-rose-400' },
  { id: 'budget', label: 'Budget Friendly 💰', color: 'from-emerald-500 to-green-400' },
  { id: 'quick', label: 'Quick Bites ⚡', color: 'from-[#96E072] to-teal-400' },
  { id: 'veg', label: 'Pure Veg 🥗', color: 'from-green-600 to-emerald-400' },
  { id: 'jain', label: 'Jain Special 🙏', color: 'from-[#A594F9] to-indigo-400' },
  { id: 'street', label: 'Street Food 🍢', color: 'from-orange-400 to-amber-500' }
];

export const CravingGalaxy = ({ onStartChat }) => {
  const [selectedMoods, setSelectedMoods] = useState([]);

  const toggleMood = (id) => {
    setSelectedMoods(prev =>
      prev.includes(id) ? prev.filter(m => m !== id) : [...prev, id]
    );
  };

  const handleProceed = () => {
    const promptText = selectedMoods.length > 0
      ? `Find ${selectedMoods.join(', ')} food`
      : 'Surprise me with something spicy and fast';
    onStartChat(promptText);
  };

  return (
    <div className="relative w-full max-w-5xl mx-auto py-12 px-4 flex flex-col items-center">
      <div className="text-center mb-8">
        <h2 className="text-3xl md:text-5xl font-black mb-3 tracking-tight">
          Craving Galaxy ✨
        </h2>
        <p className="text-white/70 max-w-xl text-base">
          Tap your current food mood constellation to let Genie craft your custom meal wish.
        </p>
      </div>

      {/* Orbiting Mood Constellation Container */}
      <div className="relative w-full max-w-2xl h-96 flex items-center justify-center my-4">
        {/* Center Genie */}
        <div className="z-10 bg-[#1E1A34]/90 p-4 rounded-full border border-white/20 shadow-2xl">
          <GenieMascot state={selectedMoods.length > 0 ? 'meal_optimization' : 'idle'} size="lg" />
        </div>

        {/* Orbit Rings */}
        <div className="absolute inset-0 rounded-full border border-white/10 animate-spin-slow pointer-events-none" />

        {/* Mood Buttons Grid */}
        <div className="absolute inset-0 grid grid-cols-2 md:grid-cols-4 gap-4 items-center justify-items-center">
          {CRAVING_MOODS.map((mood) => {
            const isSelected = selectedMoods.includes(mood.id);
            return (
              <motion.button
                key={mood.id}
                whileHover={{ scale: 1.08 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => toggleMood(mood.id)}
                className={`px-4 py-3 rounded-2xl font-bold text-sm transition-all shadow-xl backdrop-blur-md flex items-center gap-2 border ${
                  isSelected
                    ? `bg-gradient-to-r ${mood.color} text-black border-white shadow-[#96E072]/30`
                    : 'bg-white/10 border-white/15 text-white hover:bg-white/20'
                }`}
              >
                {mood.label}
              </motion.button>
            );
          })}
        </div>
      </div>

      {/* Action CTA */}
      <motion.button
        whileHover={{ scale: 1.05 }}
        whileTap={{ scale: 0.95 }}
        onClick={handleProceed}
        className="mt-6 bg-gradient-to-r from-[#A594F9] via-[#96E072] to-[#FF8A5B] text-black font-extrabold text-lg px-8 py-4 rounded-full shadow-2xl flex items-center gap-3"
      >
        <Sparkles className="w-5 h-5 text-black" />
        {selectedMoods.length > 0
          ? `Order ${selectedMoods.length} Selected Mood(s)`
          : 'Wish Anything With Genie'}
        <ArrowRight className="w-5 h-5" />
      </motion.button>
    </div>
  );
};
