import React from 'react';
import { motion } from 'framer-motion';
import { Sparkles, ArrowRight, ShieldCheck, Zap, Utensils, Heart } from 'lucide-react';
import { GenieMascot } from '../components/GenieMascot';
import { CravingGalaxy } from '../components/CravingGalaxy';
import { SmartMealStudio } from '../components/SmartMealStudio';
import { SafetyScanner } from '../components/SafetyScanner';

export const LandingPage = ({ onStartChat, onAddToCart }) => {
  return (
    <div className="w-full min-h-screen">
      {/* Chapter 01 Hero Section */}
      <section className="relative min-h-[85vh] flex flex-col items-center justify-center text-center px-4 py-16 overflow-hidden">
        {/* Background Radial Glow */}
        <div className="absolute top-1/4 left-1/2 -translate-x-1/2 w-96 h-96 bg-[#A594F9]/20 rounded-full blur-3xl pointer-events-none" />

        <div className="z-10 max-w-4xl mx-auto">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="inline-flex items-center space-x-2 bg-white/10 border border-white/15 px-4 py-2 rounded-full text-xs font-bold text-[#96E072] mb-6 shadow-xl"
          >
            <Sparkles className="w-4 h-4 text-[#96E072]" />
            <span>AccioJob India AI Open — AI Concierge</span>
          </motion.div>

          {/* Hero Headline */}
          <motion.h1
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="text-5xl md:text-8xl font-black tracking-tight leading-none mb-6"
          >
            CRAVINGS. <br />
            <span className="bg-gradient-to-r from-[#A594F9] via-[#96E072] to-[#FF8A5B] bg-clip-text text-transparent">
              Meet Your GENIE.
            </span>
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="text-lg md:text-2xl text-white/80 max-w-2xl mx-auto mb-8 font-medium"
          >
            Whatever you're craving, however you say it — Genie gets it.
          </motion.p>

          {/* Mascot Centerpiece */}
          <motion.div
            initial={{ scale: 0.8, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ delay: 0.3 }}
            className="my-6 flex justify-center"
          >
            <GenieMascot state="idle" size="lg" />
          </motion.div>

          {/* CTA Action */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.4 }}
            className="flex flex-col sm:flex-row items-center justify-center gap-4 mt-8"
          >
            <button
              onClick={() => onStartChat('Order something spicy under 300')}
              className="bg-gradient-to-r from-[#A594F9] to-[#96E072] text-black font-extrabold text-lg px-8 py-4 rounded-full shadow-2xl hover:scale-105 transition-all flex items-center gap-2"
            >
              <Sparkles className="w-5 h-5 text-black" />
              Make My Food Wish Come True
              <ArrowRight className="w-5 h-5" />
            </button>
          </motion.div>
        </div>
      </section>

      {/* Chapter 02 — Craving Galaxy */}
      <section className="py-12 bg-white/5 border-y border-white/10">
        <CravingGalaxy onStartChat={onStartChat} />
      </section>

      {/* Chapter 03 — Smart Meal Studio */}
      <section className="py-16">
        <SmartMealStudio onAddToCart={onAddToCart} />
      </section>

      {/* Chapter 04 — Safety Scanner */}
      <section className="py-12">
        <SafetyScanner />
      </section>

      {/* Footer */}
      <footer className="py-12 border-t border-white/10 text-center text-xs text-white/50">
        <p>© 2026 Twiggy Genie+ — AccioJob India AI Open Round 2. Built with FastAPI & Remote MCP Server.</p>
      </footer>
    </div>
  );
};
