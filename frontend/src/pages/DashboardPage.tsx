import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowDownRight,
  ArrowUpRight,
  BrainCircuit,
  HeartPulse,
  PlusCircle,
  PiggyBank,
  Wallet,
  AlertTriangle,
  BotMessageSquare,
} from 'lucide-react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  PieChart,
  Pie,
  Cell,
  CartesianGrid,
} from 'recharts'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'
import { formatRupees } from '../utils/currency'

const PIE_COLORS = ['#2563EB', '#10B981', '#F59E0B', '#EF4444', '#6366F1', '#06B6D4', '#8B5CF6', '#64748B']

export const DashboardPage: React.FC = () => {
  const [loading, setLoading] = useState(true)
  const [summary, setSummary] = useState<any>(null)
  const [trends, setTrends] = useState<any[]>([])
  const [recentTx, setRecentTx] = useState<any[]>([])
  const [health, setHealth] = useState<any>(null)
  const [risk, setRisk] = useState<any>(null)
  const [forecast, setForecast] = useState<any>(null)

  useEffect(() => {
    const load = async () => {
      try {
        setLoading(true)
        const [sumRes, trendRes, txRes, healthRes, riskRes, fcRes] = await Promise.all([
          apiClient.get('/api/v1/dashboard/summary'),
          apiClient.get('/api/v1/dashboard/trends?months=6'),
          apiClient.get('/api/v1/transactions?per_page=8'),
          apiClient.get('/api/v1/financial-health/score'),
          apiClient.post('/api/v1/ml/overspending-risk', { days: 30 }),
          apiClient.post('/api/v1/ml/forecast', { horizon: 'monthly', periods: 1 }),
        ])
        setSummary(sumRes.data)
        setTrends(trendRes.data.months || [])
        setRecentTx(txRes.data.transactions || [])
        setHealth(healthRes.data)
        setRisk(riskRes.data)
        setForecast(fcRes.data)
      } catch (err) {
        console.error('Dashboard load error:', err)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const categoryData = Object.entries(
    (summary?.categories && Object.keys(summary.categories).length > 0
      ? summary.categories
      : summary?.all_time_categories) || {}
  ).map(([name, value]) => ({ name, value: Number(value) }))

  return (
    <AppLayout>
      <div className="space-y-6">
        {/* Header & Quick Actions */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">Financial Overview</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              Real-time ledger metrics combined with FinSage AI ML predictions.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <Link to="/transactions" className="fs-btn-primary text-sm">
              <PlusCircle className="w-4 h-4" /> Add Transaction
            </Link>
            <Link to="/assistant" className="fs-btn-secondary text-sm">
              <BotMessageSquare className="w-4 h-4" /> Ask AI Assistant
            </Link>
          </div>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="fs-card h-28 animate-pulse bg-slate-200/50 dark:bg-navy-800/50" />
            ))}
          </div>
        ) : (
          <>
            {/* KPI Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="fs-card">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-semibold uppercase">
                  <span>Current Balance</span>
                  <Wallet className="w-4 h-4 text-primary-500" />
                </div>
                <p className="text-2xl font-bold mt-2">{formatRupees(summary?.cumulative_balance)}</p>
                <p className="text-xs text-slate-500 mt-1">All-time net balance</p>
              </div>

              <div className="fs-card">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-semibold uppercase">
                  <span>Monthly Income</span>
                  <ArrowUpRight className="w-4 h-4 text-emerald-500" />
                </div>
                <p className="text-2xl font-bold text-emerald-600 dark:text-emerald-400 mt-2">
                  {formatRupees(summary?.income)}
                </p>
                <p className="text-xs text-slate-500 mt-1">Month: {summary?.month}</p>
              </div>

              <div className="fs-card">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-semibold uppercase">
                  <span>Monthly Expenses</span>
                  <ArrowDownRight className="w-4 h-4 text-rose-500" />
                </div>
                <p className="text-2xl font-bold text-rose-600 dark:text-rose-400 mt-2">
                  {formatRupees(summary?.expense)}
                </p>
                <p className="text-xs text-slate-500 mt-1">{summary?.transaction_count || 0} transactions</p>
              </div>

              <div className="fs-card">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-semibold uppercase">
                  <span>Monthly Savings</span>
                  <PiggyBank className="w-4 h-4 text-indigo-500" />
                </div>
                <p className="text-2xl font-bold mt-2">{formatRupees(summary?.balance)}</p>
                <p className="text-xs text-slate-500 mt-1">Savings rate: {summary?.savings_rate ?? 0}%</p>
              </div>
            </div>

            {/* ML Prediction Cards */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <Link to="/financial-health" className="fs-card hover:border-primary-400 transition">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase text-slate-500">AI Financial Health</span>
                  <HeartPulse className="w-4 h-4 text-emerald-500" />
                </div>
                <p className="text-2xl font-bold mt-2">
                  {health?.score != null ? `${health.score} / 100` : 'Insufficient Data'}
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  Grade: <span className="font-semibold text-slate-700 dark:text-slate-200">{health?.grade}</span>
                </p>
              </Link>

              <Link to="/ai-insights" className="fs-card hover:border-primary-400 transition">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase text-slate-500">Overspending Risk (ML)</span>
                  <AlertTriangle className="w-4 h-4 text-amber-500" />
                </div>
                <p className="text-2xl font-bold capitalize mt-2">{risk?.risk_label || 'Unknown'}</p>
                <p className="text-xs text-slate-500 mt-1">
                  {risk?.risk_score != null ? `Score: ${(risk.risk_score * 100).toFixed(0)}%` : risk?.message}
                </p>
              </Link>

              <Link to="/ai-insights" className="fs-card hover:border-primary-400 transition">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase text-slate-500">Next Month Forecast</span>
                  <BrainCircuit className="w-4 h-4 text-indigo-500" />
                </div>
                <p className="text-2xl font-bold mt-2">
                  {forecast?.forecasts?.[0] ? formatRupees(forecast.forecasts[0].predicted) : 'Insufficient Data'}
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  {forecast?.forecasts?.[0]
                    ? `Trend: ${forecast.trend_direction} (${forecast.trend_delta_pct}%)`
                    : forecast?.message}
                </p>
              </Link>
            </div>

            {/* Charts */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="fs-card lg:col-span-2">
                <h2 className="text-base font-bold mb-4">6-Month Income vs Expenses</h2>
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={trends}>
                      <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                      <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(val: any) => formatRupees(Number(val))} />
                      <Bar dataKey="income" name="Income" fill="#10B981" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="expense" name="Expenses" fill="#2563EB" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="fs-card">
                <h2 className="text-base font-bold mb-4">Expense Distribution</h2>
                {categoryData.length === 0 ? (
                  <p className="text-sm text-slate-500 py-12 text-center">No expense data yet.</p>
                ) : (
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={categoryData}
                          dataKey="value"
                          nameKey="name"
                          cx="50%"
                          cy="50%"
                          innerRadius={50}
                          outerRadius={85}
                          paddingAngle={3}
                        >
                          {categoryData.map((_, idx) => (
                            <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip formatter={(val: any) => formatRupees(Number(val))} />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
            </div>

            {/* Recent Transactions */}
            <div className="fs-card">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-base font-bold">Recent Transactions</h2>
                <Link to="/transactions" className="text-sm text-primary-600 font-medium hover:underline">
                  View all
                </Link>
              </div>
              {recentTx.length === 0 ? (
                <p className="text-sm text-slate-500 py-6 text-center">No transactions recorded yet.</p>
              ) : (
                <div className="divide-y divide-slate-100 dark:divide-slate-800">
                  {recentTx.map((tx) => (
                    <div key={tx.id} className="py-3 flex items-center justify-between gap-4">
                      <div>
                        <p className="font-medium text-sm">{tx.description}</p>
                        <p className="text-xs text-slate-500">
                          {tx.category} · {tx.date}
                        </p>
                      </div>
                      <span
                        className={`font-semibold text-sm ${
                          tx.type === 'income' ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'
                        }`}
                      >
                        {tx.type === 'income' ? '+' : '-'}
                        {formatRupees(tx.amount)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </AppLayout>
  )
}

export default DashboardPage
