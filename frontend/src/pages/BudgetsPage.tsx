import React, { useEffect, useState } from 'react'
import { Plus, Trash2, AlertTriangle } from 'lucide-react'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'
import { formatRupees } from '../utils/currency'

const CATEGORIES = ['All', 'Food', 'Shopping', 'Travel', 'Healthcare', 'Education', 'Entertainment', 'Bills', 'Other']

export const BudgetsPage: React.FC = () => {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [modalOpen, setModalOpen] = useState(false)
  const [form, setForm] = useState({
    name: '',
    category: 'Food',
    period_type: 'monthly',
    amount_limit: '',
    alert_threshold_pct: '80',
  })

  const load = async () => {
    try {
      setLoading(true)
      const res = await apiClient.get('/api/v1/budgets')
      setData(res.data)
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiClient.post('/api/v1/budgets', {
        name: form.name,
        category: form.category,
        period_type: form.period_type,
        amount_limit: parseFloat(form.amount_limit),
        alert_threshold_pct: parseInt(form.alert_threshold_pct, 10),
      })
      setModalOpen(false)
      setForm({ name: '', category: 'Food', period_type: 'monthly', amount_limit: '', alert_threshold_pct: '80' })
      load()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to create budget')
    }
  }

  const handleDelete = async (id: number) => {
    if (!window.confirm('Delete this budget?')) return
    await apiClient.delete(`/api/v1/budgets/${id}`)
    load()
  }

  return (
    <AppLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Smart Budget Planner</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Track actual vs planned spending with ML-predicted expenses and overspending risk.
            </p>
          </div>
          <button onClick={() => setModalOpen(true)} className="fs-btn-primary text-sm">
            <Plus className="w-4 h-4" /> Create Budget
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="fs-card">
            <p className="text-xs uppercase text-slate-500 font-semibold">Total Planned</p>
            <p className="text-2xl font-bold mt-2">{formatRupees(data?.total_planned)}</p>
          </div>
          <div className="fs-card">
            <p className="text-xs uppercase text-slate-500 font-semibold">Actual Spent</p>
            <p className="text-2xl font-bold mt-2 text-primary-600">{formatRupees(data?.total_actual_spent)}</p>
          </div>
          <div className="fs-card">
            <p className="text-xs uppercase text-slate-500 font-semibold">ML Overspending Risk</p>
            <p className="text-2xl font-bold capitalize mt-2">{data?.overspending_risk?.risk_label || 'Unknown'}</p>
          </div>
        </div>

        {loading ? (
          <div className="fs-card h-32 animate-pulse" />
        ) : (data?.budgets || []).length === 0 ? (
          <div className="fs-card text-center py-10 text-sm text-slate-500">
            No budgets created yet. Click &ldquo;Create Budget&rdquo; to set your first spending limit.
          </div>
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {data.budgets.map((b: any) => {
              const barColor = b.is_over_budget ? 'bg-rose-500' : b.is_near_limit ? 'bg-amber-500' : 'bg-emerald-500'
              return (
                <div key={b.id} className="fs-card space-y-3">
                  <div className="flex items-start justify-between">
                    <div>
                      <h3 className="font-bold text-base">{b.name}</h3>
                      <p className="text-xs text-slate-500 capitalize">
                        {b.category} · {b.period_type}
                      </p>
                    </div>
                    <button onClick={() => handleDelete(b.id)} className="text-rose-500 hover:text-rose-600 p-1">
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>

                  <div className="flex justify-between text-sm">
                    <span>Spent: <b>{formatRupees(b.actual_spent)}</b></span>
                    <span>Limit: <b>{formatRupees(b.amount_limit)}</b></span>
                  </div>

                  <div className="w-full h-2.5 bg-slate-200 dark:bg-slate-800 rounded-full overflow-hidden">
                    <div
                      className={`h-full ${barColor} rounded-full transition-all`}
                      style={{ width: `${Math.min(100, b.utilization_pct)}%` }}
                    />
                  </div>

                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span>{b.utilization_pct}% utilized</span>
                    {b.predicted_period_spend != null && (
                      <span>ML Forecast: {formatRupees(b.predicted_period_spend)}</span>
                    )}
                  </div>

                  {(b.is_over_budget || b.is_near_limit) && (
                    <div className="flex items-center gap-1.5 text-xs text-amber-600 dark:text-amber-400">
                      <AlertTriangle className="w-3.5 h-3.5" />
                      <span>{b.is_over_budget ? 'Budget limit exceeded' : 'Approaching alert threshold'}</span>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-950/60 flex items-center justify-center p-4">
          <div className="fs-card w-full max-w-md">
            <h2 className="text-lg font-bold mb-4">Create Smart Budget</h2>
            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Budget Name</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Monthly Groceries & Dining"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="fs-input"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Category</label>
                  <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="fs-input">
                    {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Period</label>
                  <select value={form.period_type} onChange={(e) => setForm({ ...form, period_type: e.target.value })} className="fs-input">
                    <option value="monthly">Monthly</option>
                    <option value="weekly">Weekly</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Limit (₹)</label>
                  <input
                    type="number"
                    min="1"
                    step="0.01"
                    required
                    value={form.amount_limit}
                    onChange={(e) => setForm({ ...form, amount_limit: e.target.value })}
                    className="fs-input"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Alert at (%)</label>
                  <input
                    type="number"
                    min="10"
                    max="100"
                    required
                    value={form.alert_threshold_pct}
                    onChange={(e) => setForm({ ...form, alert_threshold_pct: e.target.value })}
                    className="fs-input"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setModalOpen(false)} className="fs-btn-secondary">Cancel</button>
                <button type="submit" className="fs-btn-primary">Save Budget</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppLayout>
  )
}

export default BudgetsPage
