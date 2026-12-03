import React, { useEffect, useState } from 'react'
import { AlertTriangle, BrainCircuit, CheckCircle2, Cpu } from 'lucide-react'
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'
import { formatRupees } from '../utils/currency'

export const AIInsightsPage: React.FC = () => {
  const [horizon, setHorizon] = useState<'monthly' | 'weekly'>('monthly')
  const [forecast, setForecast] = useState<any>(null)
  const [anomalies, setAnomalies] = useState<any[]>([])
  const [risk, setRisk] = useState<any>(null)
  const [modelStatus, setModelStatus] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  const loadAll = async (h = horizon) => {
    try {
      setLoading(true)
      const [fcRes, anomRes, riskRes, statusRes] = await Promise.all([
        apiClient.post('/api/v1/ml/forecast', { horizon: h, periods: 3 }),
        apiClient.post('/api/v1/ml/anomaly-detection', { days: 60 }),
        apiClient.post('/api/v1/ml/overspending-risk', { days: 30 }),
        apiClient.get('/api/v1/ml/model-status'),
      ])
      setForecast(fcRes.data)
      setAnomalies(anomRes.data.anomalies || [])
      setRisk(riskRes.data)
      setModelStatus(statusRes.data)
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll(horizon)
  }, [horizon])

  const chartData = [
    ...(forecast?.historical || []).map((h: any) => ({ period: h.period, actual: h.actual })),
    ...(forecast?.forecasts || []).map((f: any) => ({
      period: f.period,
      predicted: f.predicted,
      lower: f.lower_bound,
      upper: f.upper_bound,
    })),
  ]

  return (
    <AppLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">AI Insights &amp; ML Forecasting</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Real-time inference from FinSage AI&apos;s trained Scikit-learn models.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => setHorizon('monthly')}
              className={horizon === 'monthly' ? 'fs-btn-primary text-xs' : 'fs-btn-secondary text-xs'}
            >
              Monthly Forecast
            </button>
            <button
              onClick={() => setHorizon('weekly')}
              className={horizon === 'weekly' ? 'fs-btn-primary text-xs' : 'fs-btn-secondary text-xs'}
            >
              Weekly Forecast
            </button>
          </div>
        </div>

        {loading ? (
          <div className="fs-card h-48 animate-pulse" />
        ) : (
          <>
            {/* Forecast Chart */}
            <div className="fs-card">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <BrainCircuit className="w-5 h-5 text-primary-600" />
                  <h2 className="text-base font-bold">Spending Forecast ({horizon})</h2>
                </div>
                <span className="text-xs text-slate-500">
                  Status: <b>{forecast?.data_sufficiency}</b>
                </span>
              </div>
              {chartData.length === 0 ? (
                <p className="text-sm text-slate-500 py-8 text-center">{forecast?.message || 'Insufficient data for forecasting.'}</p>
              ) : (
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                      <XAxis dataKey="period" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(v: any) => formatRupees(Number(v))} />
                      <Area type="monotone" dataKey="actual" name="Actual" stroke="#10B981" fill="#10B981" fillOpacity={0.2} />
                      <Area type="monotone" dataKey="predicted" name="ML Forecast" stroke="#2563EB" fill="#2563EB" fillOpacity={0.2} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            {/* Overspending Risk + Anomalies */}
            <div className="grid lg:grid-cols-3 gap-6">
              <div className="fs-card">
                <h2 className="text-base font-bold mb-2">Overspending Risk (30d)</h2>
                <p className="text-3xl font-extrabold capitalize text-primary-600">
                  {risk?.risk_label || 'Unknown'}
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  {risk?.risk_score != null ? `Risk Score: ${(risk.risk_score * 100).toFixed(1)}%` : risk?.message}
                </p>
                <p className="text-[11px] text-slate-400 mt-3">Model: {risk?.model_version}</p>
              </div>

              <div className="fs-card lg:col-span-2">
                <div className="flex items-center gap-2 mb-3">
                  <AlertTriangle className="w-5 h-5 text-amber-500" />
                  <h2 className="text-base font-bold">Detected Anomalies (60d)</h2>
                </div>
                {anomalies.length === 0 ? (
                  <p className="text-sm text-slate-500 py-4">No unusual transactions detected in the last 60 days.</p>
                ) : (
                  <div className="space-y-3 max-h-64 overflow-y-auto">
                    {anomalies.map((a, idx) => (
                      <div key={idx} className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 flex items-start justify-between gap-4">
                        <div>
                          <p className="font-semibold text-sm">{a.description} · {formatRupees(a.amount)}</p>
                          <p className="text-xs text-slate-500 mt-0.5">{a.explanation}</p>
                        </div>
                        <span className={`px-2 py-0.5 rounded-full text-xs font-semibold uppercase ${
                          a.severity === 'high' ? 'bg-rose-100 text-rose-700' : 'bg-amber-100 text-amber-700'
                        }`}>
                          {a.severity}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Model Registry Health */}
            <div className="fs-card">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Cpu className="w-5 h-5 text-indigo-500" />
                  <h2 className="text-base font-bold">ML Model Registry Status</h2>
                </div>
                <span className="text-xs font-semibold text-emerald-600 inline-flex items-center gap-1">
                  <CheckCircle2 className="w-4 h-4" /> {modelStatus?.models_loaded}/{modelStatus?.total_models} Loaded
                </span>
              </div>
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {(modelStatus?.models || []).map((m: any) => (
                  <div key={m.model_name} className="p-3 rounded-xl bg-slate-50 dark:bg-navy-800/60 text-xs">
                    <p className="font-bold">{m.model_name}</p>
                    <p className="text-slate-500 mt-0.5">{m.algorithm}</p>
                    <p className="text-slate-400 mt-1">v{m.version} · {m.status}</p>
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

export default AIInsightsPage
