import React from 'react';
import { motion } from 'framer-motion';
import { GitBranch, ShieldCheck } from 'lucide-react';

export const AutoRecovery = ({ recoveryData, onSelectBranch }) => {
  if (!recoveryData?.branches?.length) return null;

  return (
    <div className="w-full bg-[#2A2244] border border-[#FF8A5B]/30 rounded-3xl p-6 my-6 shadow-2xl">
      <div className="flex items-center space-x-3 mb-4">
        <div className="w-10 h-10 rounded-full bg-[#FF8A5B]/20 text-[#FF8A5B] flex items-center justify-center font-bold">
          <GitBranch className="w-5 h-5" />
        </div>
        <div>
          <h4 className="font-black text-lg text-white">Plot Twist! 🔀</h4>
          <p className="text-xs text-white/70">Your exact match wasn't available, but safe delicious branches are ahead:</p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-6">
        {recoveryData.branches.map((b, idx) => (
          <motion.div
            key={idx}
            whileHover={{ scale: 1.03 }}
            className="bg-white/5 border border-white/10 p-5 rounded-2xl flex flex-col justify-between hover:border-[#96E072] transition-all"
          >
            <div>
              <span className="text-[10px] font-bold uppercase tracking-wider bg-white/10 px-2 py-1 rounded-md text-[#96E072]">
                {b.type.replace('_', ' ')}
              </span>
              <h5 className="font-bold text-base mt-2 mb-1">{b.dish_name}</h5>
              <p className="text-xs text-white/60 mb-3">{b.restaurant_name}</p>
              <p className="text-xs text-white/70 mb-3">{b.description}</p>

              <div className="space-y-1 text-xs text-white/80">
                <div className="flex justify-between">
                  <span>Price:</span>
                  <span className="font-bold text-[#96E072]">₹{b.price}</span>
                </div>
                <div className="flex justify-between">
                  <span>Delivery ETA:</span>
                  <span className="font-bold">{b.delivery_eta_minutes} mins</span>
                </div>
                <div className="flex justify-between">
                  <span>Rating:</span>
                  <span className="font-bold">{b.rating ?? 'Not listed'}</span>
                </div>
                <div className="flex justify-between">
                  <span>Spice:</span>
                  <span className="font-bold">{b.spice_level ?? 'Not listed'}/5</span>
                </div>
                <div className="flex justify-between">
                  <span>Allergens:</span>
                  <span className="font-bold">{b.allergens?.length ? b.allergens.join(', ') : 'None listed'}</span>
                </div>
              </div>
              {b.safety_verified && (
                <p className="mt-3 flex items-center gap-1 text-[10px] text-[#96E072]">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Backend safety checks passed
                </p>
              )}
            </div>

            <button
              onClick={() => onSelectBranch(b)}
              className="mt-4 w-full bg-[#96E072] text-black font-extrabold text-xs py-2.5 rounded-xl hover:brightness-110 transition-all"
            >
              Accept & Select
            </button>
          </motion.div>
        ))}
      </div>
    </div>
  );
};
