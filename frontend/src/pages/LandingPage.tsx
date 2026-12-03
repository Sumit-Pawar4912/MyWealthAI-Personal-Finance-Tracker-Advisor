import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  ArrowRight,
  BrainCircuit,
  HeartPulse,
  Receipt,
  Repeat,
  ShieldCheck,
  Sparkles,
  Target,
  Wallet,
  BotMessageSquare,
  Calculator,
  Sun,
  Moon,
} from 'lucide-react'
import { FinSageLogo } from '../components/FinSageLogo'
import { useTheme } from '../context/ThemeContext'
import { formatRupees } from '../utils/currency'

export const LandingPage: React.FC = () => {
  const { theme, toggleTheme } = useTheme()
  const [previewTab, setPreviewTab] = useState<'health' | 'forecast' | 'assistant'>('health')
  const [monthlySip, setMonthlySip] = useState(10000)
  const [sipYears, setSipYears] = useState(10)

  // Live illustrative SIP calculation (12% p.a. assumed)
  const r = 0.12 / 12
  const n = sipYears * 12
  const sipValue = monthlySip * (((Math.pow(1 + r, n) - 1) / r) * (1 + r))
  const sipInvested = monthlySip * n

  const features = [
    {
      icon: HeartPulse,
      title: 'AI Financial Health Score',
      desc: 'ML-driven 0–100 wellness score with explainable behavioral factors and month-over-month tracking.',
      color: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/40',
    },
    {
      icon: Wallet,
      title: 'Smart Budget Planner',
      desc: 'Monthly & weekly category budgets paired with ML spending forecasts and overspending risk alerts.',
      color: 'text-primary-600 bg-primary-50 dark:bg-primary-950/40',
    },
    {
      icon: Receipt,
      title: 'OCR Receipt Scanner',
      desc: 'Upload receipts to extract merchant, date, tax, and total with OpenCV + ML category prediction.',
      color: 'text-indigo-600 bg-indigo-50 dark:bg-indigo-950/40',
    },
    {
      icon: BrainCircuit,
      title: 'Anomaly & Forecast Engine',
      desc: 'Isolation Forest outlier detection and time-aware spending forecasts with uncertainty bands.',
      color: 'text-amber-600 bg-amber-50 dark:bg-amber-950/40',
    },
    {
      icon: Repeat,
      title: 'Subscription Tracker',
      desc: 'Automatically detect recurring bills, price hikes, and upcoming renewal dates.',
      color: 'text-rose-600 bg-rose-50 dark:bg-rose-950/40',
    },
    {
      icon: BotMessageSquare,
      title: 'Voice + RAG AI Assistant',
      desc: 'Ask questions about your actual finances using Groq LLaMA 3.3, FAISS retrieval, and Whisper voice.',
      color: 'text-cyan-600 bg-cyan-50 dark:bg-cyan-950/40',
    },
  ]

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-navy-950 text-slate-900 dark:text-slate-100">
      {/* Header */}
      <header className="sticky top-0 z-30 bg-white/85 dark:bg-navy-900/85 backdrop-blur border-b border-slate-200 dark:border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <FinSageLogo size={34} />
          <div className="flex items-center gap-3">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <Link to="/login" className="fs-btn-secondary text-sm py-2">
              Sign In
            </Link>
            <Link to="/register" className="fs-btn-primary text-sm py-2">
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 lg:py-20">
        <div className="grid lg:grid-cols-2 gap-12 items-center">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45 }}
          >
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary-50 dark:bg-primary-950/60 border border-primary-200 dark:border-primary-800 text-primary-700 dark:text-primary-300 text-xs font-semibold mb-5">
              <Sparkles className="w-3.5 h-3.5" />
              FinSage AI – Intelligent Personal Finance &amp; Wealth Management
            </div>
            <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-slate-900 dark:text-white leading-tight">
              Smarter Money.{' '}
              <span className="text-transparent bg-clip-text bg-gradient-to-r from-primary-600 to-indigo-500">
                Better Decisions.
              </span>
            </h1>
            <p className="mt-5 text-lg text-slate-600 dark:text-slate-300 leading-relaxed">
              Take command of your personal finances with real trained ML models, automated expense
              categorization, OCR receipt scanning, smart budgets, and a voice-enabled RAG AI assistant.
            </p>
            <div className="mt-8 flex flex-wrap gap-4">
              <Link to="/register" className="fs-btn-primary px-6 py-3 text-base">
                Create Free Account <ArrowRight className="w-4 h-4" />
              </Link>
              <Link to="/login" className="fs-btn-secondary px-6 py-3 text-base">
                Sign In to Dashboard
              </Link>
            </div>
            <div className="mt-8 flex flex-wrap items-center gap-6 text-sm text-slate-500 dark:text-slate-400">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-emerald-500" /> User-Isolated Data
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Target className="w-4 h-4 text-primary-500" /> Real Trained ML Models
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Sparkles className="w-4 h-4 text-indigo-500" /> INR (₹) Native
              </span>
            </div>
          </motion.div>

          {/* Interactive Preview Widget */}
          <motion.div
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.45, delay: 0.1 }}
            className="fs-card bg-gradient-to-br from-navy-900 to-navy-800 text-white border-slate-700 p-6 sm:p-8"
          >
            <div className="flex gap-2 mb-6 bg-white/5 p-1 rounded-xl">
              {([
                { id: 'health', label: 'Health Score' },
                { id: 'forecast', label: 'ML Forecast' },
                { id: 'assistant', label: 'AI Assistant' },
              ] as const).map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setPreviewTab(tab.id)}
                  className={`flex-1 py-2 px-3 rounded-lg text-xs font-semibold transition ${
                    previewTab === tab.id ? 'bg-primary-600 text-white shadow' : 'text-slate-300 hover:text-white'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            {previewTab === 'health' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs uppercase tracking-wider text-slate-400">AI Financial Health</p>
                    <p className="text-3xl font-bold mt-1">
                      84.5 <span className="text-sm font-normal text-emerald-400">/ 100 · Excellent</span>
                    </p>
                  </div>
                  <span className="px-3 py-1 rounded-full bg-emerald-500/20 text-emerald-300 text-xs font-semibold">
                    Low Risk
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="p-3.5 rounded-xl bg-white/5 border border-white/10">
                    <p className="text-xs text-slate-400">Savings Rate</p>
                    <p className="text-lg font-bold text-emerald-400 mt-0.5">+14.2 pts</p>
                  </div>
                  <div className="p-3.5 rounded-xl bg-white/5 border border-white/10">
                    <p className="text-xs text-slate-400">Budget Adherence</p>
                    <p className="text-lg font-bold text-primary-400 mt-0.5">92% On Track</p>
                  </div>
                </div>
              </div>
            )}

            {previewTab === 'forecast' && (
              <div className="space-y-4">
                <p className="text-xs uppercase tracking-wider text-slate-400">Next-Month ML Expense Forecast</p>
                <p className="text-3xl font-bold text-primary-400">₹41,250.00</p>
                <p className="text-xs text-slate-300">
                  Confidence interval: ₹37,900 – ₹44,600 · Trend: <span className="text-emerald-400">-4.2% vs last month</span>
                </p>
                <div className="p-3.5 rounded-xl bg-white/5 border border-white/10 text-xs text-slate-300">
                  Top projected categories: Food (₹12,400), Bills (₹11,200), Travel (₹6,800)
                </div>
              </div>
            )}

            {previewTab === 'assistant' && (
              <div className="space-y-3 text-xs">
                <div className="p-3 rounded-xl bg-primary-600/30 border border-primary-500/40 text-white">
                  “How much did I spend on Food this month compared to last month?”
                </div>
                <div className="p-3.5 rounded-xl bg-white/5 border border-white/10 text-slate-200 leading-relaxed">
                  You spent <b>₹8,420.00</b> on Food this month — <b>14% lower</b> than last month&apos;s ₹9,790.00,
                  keeping your overall savings rate at <b>51.4%</b>.
                </div>
              </div>
            )}
          </motion.div>
        </div>
      </section>

      {/* Interactive SIP Estimator */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-16">
        <div className="fs-card grid lg:grid-cols-2 gap-8 items-center">
          <div>
            <div className="inline-flex items-center gap-2 text-xs font-semibold text-primary-600 uppercase mb-2">
              <Calculator className="w-4 h-4" /> Interactive Wealth Estimator
            </div>
            <h2 className="text-2xl font-bold">See How Consistent Monthly Savings Compound</h2>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              Adjust the sliders below for an illustrative 12% p.a. SIP projection.
            </p>
            <div className="mt-6 space-y-4">
              <div>
                <div className="flex justify-between text-sm font-medium mb-1">
                  <span>Monthly Investment</span>
                  <span className="text-primary-600 font-bold">{formatRupees(monthlySip)}</span>
                </div>
                <input
                  type="range"
                  min="1000"
                  max="100000"
                  step="1000"
                  value={monthlySip}
                  onChange={(e) => setMonthlySip(Number(e.target.value))}
                  className="w-full accent-primary-600"
                />
              </div>
              <div>
                <div className="flex justify-between text-sm font-medium mb-1">
                  <span>Time Horizon</span>
                  <span className="text-primary-600 font-bold">{sipYears} Years</span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="30"
                  step="1"
                  value={sipYears}
                  onChange={(e) => setSipYears(Number(e.target.value))}
                  className="w-full accent-primary-600"
                />
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="p-5 rounded-2xl bg-slate-50 dark:bg-navy-800">
              <p className="text-xs text-slate-500">Total Invested</p>
              <p className="text-xl font-bold mt-1">{formatRupees(sipInvested)}</p>
            </div>
            <div className="p-5 rounded-2xl bg-primary-50 dark:bg-primary-950/40 border border-primary-200 dark:border-primary-800">
              <p className="text-xs text-primary-700 dark:text-primary-300">Illustrative Future Value</p>
              <p className="text-xl font-bold text-primary-600 dark:text-primary-400 mt-1">{formatRupees(sipValue)}</p>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="py-16 bg-white dark:bg-navy-900/50 border-t border-slate-200 dark:border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-12">
            <h2 className="text-3xl font-bold">Everything You Need for Intelligent Wealth Tracking</h2>
            <p className="mt-3 text-slate-600 dark:text-slate-400">
              Built with FastAPI, PostgreSQL, Scikit-learn, LangChain + Groq, FAISS, and OpenCV.
            </p>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {features.map((f) => {
              const Icon = f.icon
              return (
                <motion.div
                  key={f.title}
                  whileHover={{ y: -4 }}
                  className="fs-card hover:shadow-card-lg transition"
                >
                  <div className={`w-11 h-11 rounded-xl flex items-center justify-center mb-4 ${f.color}`}>
                    <Icon className="w-5 h-5" />
                  </div>
                  <h3 className="text-lg font-bold mb-2">{f.title}</h3>
                  <p className="text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{f.desc}</p>
                </motion.div>
              )
            })}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 dark:border-slate-800 py-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-sm text-slate-500 dark:text-slate-400">
          <FinSageLogo size={28} />
          <p>FinSage AI – Intelligent Personal Finance &amp; Wealth Management Platform</p>
        </div>
      </footer>
    </div>
  )
}

export default LandingPage
