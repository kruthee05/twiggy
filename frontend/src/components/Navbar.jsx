import React from 'react';
import { Sparkles, ShoppingBag, Terminal, UtensilsCrossed, Compass } from 'lucide-react';

export const Navbar = ({ activeTab, setActiveTab, cartCount, openCart }) => {
  return (
    <header className="sticky top-0 z-50 backdrop-blur-md bg-[#1E1A34]/80 border-b border-white/10 px-4 py-3">
      <div className="max-w-7xl mx-auto flex items-center justify-between">
        {/* Logo */}
        <div
          onClick={() => setActiveTab('landing')}
          className="flex items-center space-x-2 cursor-pointer group"
        >
          <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-[#A594F9] to-[#96E072] flex items-center justify-center shadow-lg group-hover:scale-105 transition-transform">
            <Sparkles className="w-5 h-5 text-black" />
          </div>
          <div>
            <div className="font-black text-3xl tracking-tight flex items-center gap-1">
              Twiggy Genie<span className="text-[#96E072]">+</span>
            </div>
            <div className="text-xs text-white/60 tracking-wider uppercase font-semibold">The Foodverse</div>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav className="hidden md:flex items-center space-x-2 bg-white/5 p-1 rounded-full border border-white/10">
          <button
            onClick={() => setActiveTab('landing')}
            className={`px-6 py-2.5 rounded-full text-base font-bold transition-all ${
              activeTab === 'landing' ? 'bg-[#96E072] text-black shadow-md' : 'text-white/70 hover:text-white'
            }`}
          >
            Discover
          </button>
          <button
            onClick={() => setActiveTab('chat')}
            className={`px-6 py-2.5 rounded-full text-base font-bold transition-all flex items-center gap-2 ${
              activeTab === 'chat' ? 'bg-[#96E072] text-black shadow-md' : 'text-white/70 hover:text-white'
            }`}
          >
            <Sparkles className="w-5 h-5" />
            Genie Chat
          </button>
          <button
            onClick={() => setActiveTab('studio')}
            className={`px-6 py-2.5 rounded-full text-base font-bold transition-all flex items-center gap-2 ${
              activeTab === 'studio' ? 'bg-[#96E072] text-black shadow-md' : 'text-white/70 hover:text-white'
            }`}
          >
            <UtensilsCrossed className="w-5 h-5" />
            Meal Studio
          </button>
          <button
            onClick={() => setActiveTab('lab')}
            className={`px-6 py-2.5 rounded-full text-base font-bold transition-all flex items-center gap-2 ${
              activeTab === 'lab' ? 'bg-[#96E072] text-black shadow-md' : 'text-white/70 hover:text-white'
            }`}
          >
            <Terminal className="w-5 h-5" />
            Genie Lab
          </button>
        </nav>

        {/* Right Actions */}
        <div className="flex items-center space-x-3">
          <button
            onClick={openCart}
            className="relative bg-white/10 hover:bg-white/20 p-2.5 rounded-full transition-all border border-white/10"
          >
            <ShoppingBag className="w-5 h-5 text-[#96E072]" />
            {cartCount > 0 && (
              <span className="absolute -top-1 -right-1 bg-[#FF8A5B] text-black text-xs font-bold w-5 h-5 rounded-full flex items-center justify-center">
                {cartCount}
              </span>
            )}
          </button>

          <button
            onClick={() => setActiveTab('chat')}
            className="bg-gradient-to-r from-[#A594F9] to-[#96E072] text-black font-extrabold px-8 py-3 rounded-full text-base shadow-lg hover:brightness-110 transition-all"
          >
            Let's Eat
          </button>
        </div>
      </div>
    </header>
  );
};
