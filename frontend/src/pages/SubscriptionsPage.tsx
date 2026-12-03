import React, { useEffect, useState } from 'react'
import { RefreshCw, Check, X } from 'lucide-react'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'
import { formatRupees } from '../utils/currency'

export const SubscriptionsPage: React.FC = () => {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [detecting, setDetecting] = useState(false)

  const load = async () => {
    try {
      setLoading(true)
      const res = await apiClient.get('/api/v1/subscriptions')
      setData(res.data)
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleDetect = async () => {
    setDetecting(true)
    try {
      const res = await apiClient.post('/api/v1/subscriptions/detect')
      setData(res.data)
    } finally {
      setDetecting(false)
    }
  }

  const handleConfirm = async (id: number, confirmed: boolean) => {
    await apiClient.patch(`/api/v1/subscriptions/${id}`, { user_confirmed: confirmed, is_active: confirmed })
    load()
  }

  return (
    <AppLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Recurring Payments &amp; Subscriptions</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Detect recurring bills, upcoming renewals, and price changes from your transaction history.
            </p>
          </div>
          <button onClick={handleDetect} disabled={detecting} className="fs-btn-primary text-sm">
            <RefreshCw className={`w-4 h-4 ${detecting ? 'animate-spin' : ''}`} />
            {detecting ? 'Scanning History...' : 'Scan Transactions'}
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="fs-card">
            <p className="text-xs uppercase text-slate-500 font-semibold">Active Subscriptions</p>
            <p className="text-2xl font-bold mt-2">{data?.active_count ?? 0}</p>
          </div>
          <div className="fs-card">
            <p className="text-xs uppercase text-slate-500 font-semibold">Est. Monthly Cost</p>
            <p className="text-2xl font-bold mt-2 text-primary-600">{formatRupees(data?.monthly_estimated_cost)}</p>
          </div>
          <div className="fs-card">
            <p className="text-xs uppercase text-slate-500 font-semibold">Est. Annual Cost</p>
            <p className="text-2xl font-bold mt-2">{formatRupees(data?.annual_estimated_cost)}</p>
          </div>
        </div>

        {loading ? (
          <div className="fs-card h-32 animate-pulse" />
        ) : (data?.subscriptions || []).length === 0 ? (
          <div className="fs-card text-center py-10 text-sm text-slate-500">
            No recurring payments detected yet. Click &ldquo;Scan Transactions&rdquo; to analyze your history.
          </div>
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {data.subscriptions.map((s: any) => (
              <div key={s.id} className="fs-card flex items-start justify-between gap-4">
                <div>
                  <h3 className="font-bold">{s.merchant_name}</h3>
                  <p className="text-xs text-slate-500 capitalize">
                    {s.cadence} · {s.category} · Next due: {s.next_expected_date}
                  </p>
                  <p className="text-lg font-bold mt-2">{formatRupees(s.last_amount)}</p>
                  {s.price_change_pct !== 0 && (
                    <p className="text-xs text-amber-600 mt-0.5">
                      Price change: {s.price_change_pct > 0 ? '+' : ''}{s.price_change_pct}%
                    </p>
                  )}
                </div>
                <div className="flex gap-1.5">
                  <button
                    onClick={() => handleConfirm(s.id, true)}
                    className="p-2 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600"
                    title="Confirm recurring"
                  >
                    <Check className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => handleConfirm(s.id, false)}
                    className="p-2 rounded-lg bg-rose-50 dark:bg-rose-950/40 text-rose-600"
                    title="Not recurring"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  )
}

export default SubscriptionsPage
