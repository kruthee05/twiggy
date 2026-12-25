import React, { useState, useEffect } from 'react';
import { Navbar } from './components/Navbar';
import { CartDrawer } from './components/CartDrawer';
import { LandingPage } from './pages/LandingPage';
import { GenieChatPage } from './pages/GenieChatPage';
import { SmartMealStudio } from './components/SmartMealStudio';
import { GenieLab } from './components/GenieLab';
import { evalAuth, fetchCart, updateCartItem, previewOrderApi } from './services/api';

export function App() {
  const [activeTab, setActiveTab] = useState('landing');
  const [initialChatPrompt, setInitialChatPrompt] = useState('');
  const [isCartOpen, setIsCartOpen] = useState(false);
  const [cart, setCart] = useState(null);

  useEffect(() => {
    // Auto-init eval auth token
    evalAuth().then(() => loadCart()).catch(err => console.error(err));
  }, []);

  const loadCart = async () => {
    try {
      const c = await fetchCart();
      setCart(c);
    } catch (e) {
      console.error(e);
    }
  };

  const handleStartChat = (promptText = '') => {
    setInitialChatPrompt(promptText);
    setActiveTab('chat');
  };

  const handleAddToCart = async (dishId) => {
    try {
      const res = await updateCartItem('add', dishId, 1);
      setCart(res);
      setIsCartOpen(true);
      return res;
    } catch (e) {
      console.error(e);
      return { error: e.message };
    }
  };

  const handleUpdateQuantity = async (action, dishId, quantity) => {
    try {
      const res = await updateCartItem(action, dishId, quantity);
      setCart(res);
    } catch (e) {
      console.error(e);
    }
  };

  const handlePreviewOrderFromCart = () => {
    setActiveTab('chat');
    handleStartChat('Show order preview for my cart items');
  };

  const cartCount = cart && cart.items ? cart.items.reduce((acc, item) => acc + item.quantity, 0) : 0;

  return (
    <div className="min-h-screen flex flex-col bg-[#1E1A34] text-white selection:bg-[#96E072] selection:text-black">
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        cartCount={cartCount}
        openCart={() => setIsCartOpen(true)}
      />

      <main className="flex-1">
        {activeTab === 'landing' && (
          <LandingPage
            onStartChat={handleStartChat}
            onAddToCart={handleAddToCart}
          />
        )}
        {activeTab === 'chat' && (
          <GenieChatPage
            initialPrompt={initialChatPrompt}
            onOpenCart={() => setIsCartOpen(true)}
            onCartUpdated={loadCart}
          />
        )}
        {activeTab === 'studio' && (
          <div className="py-8">
            <SmartMealStudio onAddToCart={handleAddToCart} />
          </div>
        )}
        {activeTab === 'lab' && (
          <GenieLab />
        )}
      </main>

      <CartDrawer
        isOpen={isCartOpen}
        onClose={() => setIsCartOpen(false)}
        cart={cart}
        onUpdateQuantity={handleUpdateQuantity}
        onPreviewOrder={handlePreviewOrderFromCart}
      />
    </div>
  );
}

export default App;
