import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { ShieldCheck, AlertTriangle, Check, RefreshCw } from 'lucide-react';
import { getSafetyScanApi } from '../services/api';

export const SafetyScanner = () => {
  const [isScanning, setIsScanning] = useState(false);
  const [scan, setScan] = useState(null);
  const [error, setError] = useState('');

  const startScan = async () => {
    setIsScanning(true);
    setError('');
    try {
      setScan(await getSafetyScanApi());
    } catch (scanError) {
      setScan(null);
      setError(scanError.message || 'The safety scan could not be completed.');
    } finally {
      setIsScanning(false);
    }
  };

  useEffect(() => {
    startScan();
  }, []);

  return (
    <div className="w-full max-w-4xl mx-auto my-12 bg-[#2A2244] border border-white/10 rounded-3xl p-8 relative overflow-hidden shadow-2xl">
      {/* Laser Scanning Animation Overlay */}
      {isScanning && (
        <motion.div
          initial={{ y: 0 }}
          animate={{ y: [0, 300, 0] }}
          transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
          className="absolute left-0 right-0 h-1 bg-gradient-to-r from-transparent via-[#96E072] to-transparent shadow-[0_0_15px_#96E072] z-20"
        />
      )}

      <div className="flex flex-col md:flex-row items-center justify-between gap-6 mb-8 z-10 relative">
        <div className="flex items-center space-x-4">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-[#96E072] to-[#A594F9] p-0.5 flex items-center justify-center">
            <div className="w-full h-full bg-[#1E1A34] rounded-2xl flex items-center justify-center">
              <ShieldCheck className="w-8 h-8 text-[#96E072]" />
            </div>
          </div>
          <div>
            <span className="text-[#96E072] font-bold text-xs uppercase tracking-wider">Genie Security Scanner</span>
            <h3 className="text-2xl font-black">Checked By Genie 🛡️</h3>
            <p className="text-white/60 text-xs">
              Live catalogue checks based on your profile; ETA values are estimates.
            </p>
          </div>
        </div>

        <button
          onClick={startScan}
          disabled={isScanning}
          className="bg-white/10 hover:bg-white/20 text-white border border-white/15 px-5 py-2.5 rounded-full text-sm font-bold flex items-center gap-2 transition-all"
        >
          <RefreshCw className={`w-4 h-4 ${isScanning ? 'animate-spin' : ''}`} />
          {isScanning ? 'Scanning Catalogue...' : 'Re-Run Live Scanner'}
        </button>
      </div>

      {error && (
        <div role="alert" className="mb-4 rounded-xl border border-red-400/30 bg-red-500/10 p-3 text-sm text-red-200">
          Safety scan unavailable: {error}
        </div>
      )}
      {scan && (
        <p className="mb-4 text-xs text-white/50">
          {scan.restaurant_count} restaurants · {scan.dish_count} dishes · scanned {new Date(scan.scanned_at).toLocaleString()}
        </p>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 z-10 relative">
        {(scan?.checks || []).map((c) => (
          <div key={c.label} className="bg-white/5 border border-white/10 p-4 rounded-2xl flex items-start space-x-3">
            <div className={`w-6 h-6 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5 ${
              c.status === 'pass' ? 'bg-[#96E072]/20 text-[#96E072]' : 'bg-amber-400/20 text-amber-300'
            }`}>
              {c.status === 'pass' ? <Check className="w-4 h-4" /> : <AlertTriangle className="w-4 h-4" />}
            </div>
            <div>
              <div className="font-bold text-sm text-white">{c.label}</div>
              <div className="text-xs text-white/60 mt-0.5">{c.detail}</div>
            </div>
          </div>
        ))}
      </div>
      {!scan && !isScanning && !error && (
        <p className="text-sm text-white/60">The scan has not run yet.</p>
      )}
    </div>
  );
};
