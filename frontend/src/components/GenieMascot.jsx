import React from 'react';
import { motion } from 'framer-motion';

export const GenieMascot = ({ state = 'idle', size = 'md' }) => {
  const sizeClasses = {
    sm: 'w-12 h-12',
    md: 'w-24 h-24',
    lg: 'w-40 h-40',
    xl: 'w-64 h-64'
  }[size] || 'w-24 h-24';

  const getMascotColor = () => {
    switch(state) {
      case 'safety_checking': return 'from-[#735DA5] via-[#A594F9] to-[#E5D9F2]';
      case 'safety_violation': return 'from-[#FF8A5B] via-[#E53935] to-[#FF8A5B]';
      case 'meal_optimization': return 'from-[#96E072] via-[#A594F9] to-[#FFF5E4]';
      case 'order_confirmed': return 'from-[#96E072] via-[#4CAF50] to-[#81C784]';
      default: return 'from-[#A594F9] via-[#735DA5] to-[#E5D9F2]';
    }
  };

  return (
    <div className={`relative flex items-center justify-center ${sizeClasses}`}>
      {/* Background Glow */}
      <motion.div
        animate={{
          scale: [1, 1.15, 1],
          opacity: [0.3, 0.6, 0.3]
        }}
        transition={{ duration: 3, repeat: Infinity, ease: 'easeInOut' }}
        className={`absolute inset-0 rounded-full bg-gradient-to-tr ${getMascotColor()} blur-xl`}
      />

      {/* Main Mascot Body */}
      <motion.div
        animate={{
          y: state === 'searching' ? [0, -10, 0] : [0, -6, 0],
          rotate: state === 'meal_optimization' ? [0, 5, -5, 0] : [0, 2, -2, 0]
        }}
        transition={{ duration: 2.5, repeat: Infinity, ease: 'easeInOut' }}
        className={`relative w-full h-full rounded-full bg-gradient-to-tr ${getMascotColor()} shadow-2xl flex flex-col items-center justify-center p-3 border-2 border-white/20`}
      >
        {/* Floating Genie Ears / Swirl */}
        <div className="absolute -top-3 w-6 h-6 rounded-full bg-white/40 blur-xs animate-pulse" />

        {/* Eyes & Expression */}
        <div className="flex space-x-3 items-center mb-1">
          <motion.div
            animate={{ scaleY: [1, 0.1, 1] }}
            transition={{ duration: 4, repeat: Infinity, repeatDelay: 2 }}
            className="w-3 h-4 bg-[#0F0C20] rounded-full flex items-center justify-center"
          >
            <div className="w-1 h-1 bg-white rounded-full translate-x-0.5 -translate-y-0.5" />
          </motion.div>
          <motion.div
            animate={{ scaleY: [1, 0.1, 1] }}
            transition={{ duration: 4, repeat: Infinity, repeatDelay: 2 }}
            className="w-3 h-4 bg-[#0F0C20] rounded-full flex items-center justify-center"
          >
            <div className="w-1 h-1 bg-white rounded-full translate-x-0.5 -translate-y-0.5" />
          </motion.div>
        </div>

        {/* Mouth */}
        {state === 'safety_violation' ? (
          <div className="w-4 h-1.5 bg-[#0F0C20] rounded-full" />
        ) : state === 'order_confirmed' ? (
          <div className="w-5 h-3 border-b-3 border-[#0F0C20] rounded-b-full" />
        ) : (
          <div className="w-4 h-2 border-b-2 border-[#0F0C20] rounded-b-full" />
        )}

        {/* State Badge / Icon Overlay */}
        {state === 'safety_checking' && (
          <div className="absolute -bottom-1 right-0 bg-[#1E1A34] border border-[#96E072] text-[#96E072] text-[10px] px-1.5 py-0.5 rounded-full font-bold">
            🛡️ Safe
          </div>
        )}
        {state === 'meal_optimization' && (
          <div className="absolute -top-2 text-lg">👨‍🍳</div>
        )}
      </motion.div>
    </div>
  );
};
