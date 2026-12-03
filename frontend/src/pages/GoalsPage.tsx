import React, { useEffect, useState } from 'react'
import { Plus, Target, Trash2 } from 'lucide-react'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'
import { formatRupees } from '../utils/currency'

export const GoalsPage: React.FC = () => {
  const [goals, setGoals] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [modalOpen, setModalOpen] = useState(false)
  const [contribGoal, setContribGoal] = useState<any>(null)
  const [contribAmt, setContribAmt] = useState('')
  const [form, setForm] = useState({
    name: '',
    category: 'Emergency Fund',
    target_amount: '',
    current_amount: '0',
    target_date: '',
    priority: 'medium',
  })

  const load = async () => {
    try {
      setLoading(true)
      const res = await apiClient.get('/api/v1/goals')
      setGoals(res.data.goals || [])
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
      await apiClient.post('/api/v1/goals', {
        ...form,
        target_amount: parseFloat(form.target_amount),
        current_amount: parseFloat(form.current_amount || '0'),
      })
      setModalOpen(false)
      setForm({ name: '', category: 'Emergency Fund', target_amount: '', current_amount: '0', target_date: '', priority: 'medium' })
      load()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to create goal')
    }
  }

  const handleContribute = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!contribGoal) return
    try {
      await apiClient.post(`/api/v1/goals/${contribGoal.id}/contribute`, {
        amount: parseFloat(contribAmt),
      })
      setContribGoal(null)
      setContribAmt('')
      load()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to add contribution')
    }
  }

  const handleDelete = async (id: number) => {
    if (!window.confirm('Delete this goal?')) return
    await apiClient.delete(`/api/v1/goals/${id}`)
    load()
  }

  return (
    <AppLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Financial Goal Planner</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Plan personal milestones with deterministic monthly savings targets & ML completion estimates.
            </p>
          </div>
          <button onClick={() => setModalOpen(true)} className="fs-btn-primary text-sm">
            <Plus className="w-4 h-4" /> New Goal
          </button>
        </div>

        {loading ? (
          <div className="fs-card h-32 animate-pulse" />
        ) : goals.length === 0 ? (
          <div className="fs-card text-center py-10 text-sm text-slate-500">
            No financial goals yet. Create an Emergency Fund, Laptop, or Vacation goal to get started.
          </div>
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {goals.map((g) => (
              <div key={g.id} className="fs-card space-y-3">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2.5">
                    <Target className="w-5 h-5 text-primary-600" />
                    <div>
                      <h3 className="font-bold">{g.name}</h3>
                      <p className="text-xs text-slate-500">{g.category} · Target: {g.target_date}</p>
                    </div>
                  </div>
                  <button onClick={() => handleDelete(g.id)} className="text-rose-500 p-1">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>

                <div className="flex justify-between text-sm">
                  <span>Saved: <b>{formatRupees(g.current_amount)}</b></span>
                  <span>Target: <b>{formatRupees(g.target_amount)}</b></span>
                </div>

                <div className="w-full h-2.5 bg-slate-200 dark:bg-slate-800 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-emerald-500 rounded-full"
                    style={{ width: `${g.progress_pct}%` }}
                  />
                </div>

                <div className="grid grid-cols-2 gap-2 text-xs text-slate-600 dark:text-slate-400 pt-1">
                  <div>Required / mo: <b>{formatRupees(g.required_monthly_savings)}</b></div>
                  <div>Status: <b className="capitalize">{g.status}</b> ({g.progress_pct}%)</div>
                </div>

                {g.status !== 'completed' && (
                  <button
                    onClick={() => setContribGoal(g)}
                    className="fs-btn-secondary w-full text-xs py-2"
                  >
                    + Add Contribution
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-950/60 flex items-center justify-center p-4">
          <div className="fs-card w-full max-w-md">
            <h2 className="text-lg font-bold mb-4">Create Financial Goal</h2>
            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Goal Name</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Emergency Fund"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="fs-input"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Target Amount (₹)</label>
                  <input
                    type="number"
                    min="1"
                    step="0.01"
                    required
                    value={form.target_amount}
                    onChange={(e) => setForm({ ...form, target_amount: e.target.value })}
                    className="fs-input"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Already Saved (₹)</label>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={form.current_amount}
                    onChange={(e) => setForm({ ...form, current_amount: e.target.value })}
                    className="fs-input"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Target Date</label>
                <input
                  type="date"
                  required
                  value={form.target_date}
                  onChange={(e) => setForm({ ...form, target_date: e.target.value })}
                  className="fs-input"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setModalOpen(false)} className="fs-btn-secondary">Cancel</button>
                <button type="submit" className="fs-btn-primary">Create Goal</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {contribGoal && (
        <div className="fixed inset-0 z-50 bg-slate-950/60 flex items-center justify-center p-4">
          <div className="fs-card w-full max-w-sm">
            <h2 className="text-lg font-bold mb-2">Contribute to {contribGoal.name}</h2>
            <form onSubmit={handleContribute} className="space-y-4">
              <input
                type="number"
                min="1"
                step="0.01"
                required
                placeholder="Amount (₹)"
                value={contribAmt}
                onChange={(e) => setContribAmt(e.target.value)}
                className="fs-input"
              />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setContribGoal(null)} className="fs-btn-secondary">Cancel</button>
                <button type="submit" className="fs-btn-primary">Add Funds</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppLayout>
  )
}

export default GoalsPage
