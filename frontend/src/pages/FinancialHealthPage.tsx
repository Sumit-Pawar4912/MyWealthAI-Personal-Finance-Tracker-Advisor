import React, { useEffect, useState } from 'react'
import { HeartPulse, TrendingUp, TrendingDown } from 'lucide-react'
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'

export const FinancialHealthPage: React.FC = () => {
  const [health, setHealth] = useState<any>(null)
  const [history, setHistory] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const load = async () => {
      try {
        setLoading(true)
        const [sRes, hRes] = await Promise.all([
          apiClient.get('/api/v1/financial-health/score'),
          apiClient.get('/api/v1/financial-health/history'),
        ])
        setHealth(sRes.data)
        setHistory(hRes.data.history || [])
      } catch (err) {
        console.error(err)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  return (
    <AppLayout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">AI Financial Health Score</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            ML-evaluated wellness score (0–100) with explainable behavioral factor attribution.
          </p>
        </div>

        {loading ? (
          <div className="fs-card h-40 animate-pulse" />
        ) : (
          <>
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="fs-card flex flex-col justify-between">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase text-slate-500">Current Score</span>
                  <HeartPulse className="w-5 h-5 text-emerald-500" />
                </div>
                <div className="my-4">
                  <p className="text-5xl font-extrabold text-primary-600 dark:text-primary-400">
                    {health?.score != null ? health.score : '—'}
                    <span className="text-lg font-normal text-slate-400"> / 100</span>
                  </p>
                  <p className="text-sm font-semibold mt-2">{health?.grade}</p>
                </div>
                {health?.previous_month_comparison && (
                  <div className="text-xs flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                    {health.previous_month_comparison.delta >= 0 ? (
                      <TrendingUp className="w-4 h-4 text-emerald-500" />
                    ) : (
                      <TrendingDown className="w-4 h-4 text-rose-500" />
                    )}
                    <span>
                      {health.previous_month_comparison.delta >= 0 ? '+' : ''}
                      {health.previous_month_comparison.delta} pts vs {health.previous_month_comparison.previous_month}
                    </span>
                  </div>
                )}
                <p className="text-[11px] text-slate-400 mt-2">
                  Model: {health?.model_version} · Data: {health?.data_sufficiency}
                </p>
              </div>

              <div className="fs-card lg:col-span-2">
                <h2 className="text-base font-bold mb-4">Historical Health Trend</h2>
                {history.length === 0 ? (
                  <p className="text-sm text-slate-500 py-10 text-center">No historical snapshots yet.</p>
                ) : (
                  <div className="h-56">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={history}>
                        <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                        <XAxis dataKey="period_month" tick={{ fontSize: 12 }} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                        <Tooltip />
                        <Line type="monotone" dataKey="score" stroke="#2563EB" strokeWidth={3} dot={{ r: 4 }} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
            </div>

            {health?.factors?.length > 0 && (
              <div className="fs-card">
                <h2 className="text-base font-bold mb-4">Explainable Contributing Factors</h2>
                <div className="grid md:grid-cols-2 gap-4">
                  {health.factors.map((f: any) => (
                    <div key={f.feature} className="p-4 rounded-xl bg-slate-50 dark:bg-navy-800/60 flex items-center justify-between">
                      <div>
                        <p className="font-semibold text-sm">{f.label}</p>
                        <p className="text-xs text-slate-500">Observed value: {f.value}</p>
                      </div>
                      <span
                        className={`text-sm font-bold ${
                          f.impact_points >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'
                        }`}
                      >
                        {f.impact_points >= 0 ? '+' : ''}
                        {f.impact_points} pts
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="fs-card">
              <h2 className="text-base font-bold mb-4">Personalized Financial Education</h2>
              <div className="space-y-3">
                {(health?.recommendations || []).map((rec: any, i: number) => (
                  <div key={i} className="p-4 rounded-xl border border-slate-200 dark:border-slate-800">
                    <div className="flex items-center justify-between">
                      <h3 className="font-semibold text-sm">{rec.title}</h3>
                      <span className="text-xs uppercase px-2 py-0.5 rounded-full bg-primary-50 dark:bg-primary-950/60 text-primary-600">
                        {rec.priority}
                      </span>
                    </div>
                    <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">{rec.description}</p>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}
      </div>
    </AppLayout>
  )
}

export default FinancialHealthPage
