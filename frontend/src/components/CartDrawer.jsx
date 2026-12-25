import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, Trash2, Plus, Minus, ShieldCheck, ArrowRight, Sparkles } from 'lucide-react';

export const CartDrawer = ({ isOpen, onClose, cart, onUpdateQuantity, onPreviewOrder }) => {
  if (!isOpen) return null;

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm">
        <motion.div
          initial={{ x: '100%' }}
          animate={{ x: 0 }}
          exit={{ x: '100%' }}
          transition={{ type: 'spring', damping: 25, stiffness: 200 }}
          className="w-full max-w-md h-full bg-[#1E1A34] border-l border-white/10 p-6 flex flex-col justify-between shadow-2xl overflow-y-auto"
        >
          {/* Header */}
          <div>
            <div className="flex items-center justify-between border-b border-white/10 pb-4 mb-6">
              <div className="flex items-center space-x-2">
                <span className="text-xl">🛍️</span>
                <h3 className="font-black text-xl">Your Foodverse Cart</h3>
              </div>
              <button
                onClick={onClose}
                className="p-2 rounded-full hover:bg-white/10 text-white/70 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Restaurant Info */}
            {cart && cart.restaurant_name && (
              <div className="bg-white/5 border border-white/10 p-3 rounded-2xl mb-4 flex justify-between items-center text-xs">
                <span className="font-bold text-[#96E072]">Ordering from: {cart.restaurant_name}</span>
                <span className="text-white/60">ETA: {cart.delivery_eta_minutes} mins</span>
              </div>
            )}

            {/* Cart Items List */}
            {cart && cart.items && cart.items.length > 0 ? (
              <div className="space-y-4">
                {cart.items.map((item) => (
                  <div key={item.id} className="bg-white/5 border border-white/10 p-4 rounded-2xl flex items-center justify-between">
                    <div>
                      <h4 className="font-bold text-sm mb-1">{item.name}</h4>
                      <div className="text-xs text-[#96E072] font-semibold">₹{item.item_total}</div>
                    </div>

                    <div className="flex items-center space-x-2 bg-white/10 p-1 rounded-xl">
                      <button
                        onClick={() => onUpdateQuantity('set_quantity', item.dish_id, item.quantity - 1)}
                        className="p-1 hover:bg-white/20 rounded-lg text-white"
                      >
                        <Minus className="w-3.5 h-3.5" />
                      </button>
                      <span className="font-bold text-xs px-2">{item.quantity}</span>
                      <button
                        onClick={() => onUpdateQuantity('set_quantity', item.dish_id, item.quantity + 1)}
                        className="p-1 hover:bg-white/20 rounded-lg text-white"
                      >
                        <Plus className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-20 text-white/50">
                Cart is empty. Ask Genie to add something delicious!
              </div>
            )}
          </div>

          {/* Checkout Footer */}
          {cart && cart.items && cart.items.length > 0 && (
            <div className="border-t border-white/10 pt-4 mt-6">
              <div className="space-y-2 text-sm mb-4">
                <div className="flex justify-between text-white/70">
                  <span>Subtotal</span>
                  <span>₹{cart.subtotal}</span>
                </div>
                <div className="flex justify-between text-white/70">
                  <span>Delivery Fee</span>
                  <span>₹{cart.delivery_fee}</span>
                </div>
                <div className="flex justify-between font-extrabold text-base pt-2 border-t border-white/10 text-white">
                  <span>Total Amount</span>
                  <span className="text-[#96E072]">₹{cart.total_amount}</span>
                </div>
              </div>

              <button
                onClick={() => {
                  onClose();
                  onPreviewOrder();
                }}
                className="w-full bg-gradient-to-r from-[#A594F9] to-[#96E072] text-black font-extrabold py-3.5 rounded-2xl shadow-xl flex items-center justify-center gap-2 hover:scale-[1.02] transition-all"
              >
                <span>Proceed to Order Preview</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          )}
        </motion.div>
      </div>
    </AnimatePresence>
  );
};
