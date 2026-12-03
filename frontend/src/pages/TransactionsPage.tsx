import React, { useEffect, useState } from 'react'
import {
  Plus,
  Search,
  Sparkles,
  Upload,
  Pencil,
  Trash2,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'
import { formatRupees } from '../utils/currency'

const CATEGORIES = ['Salary', 'Food', 'Shopping', 'Travel', 'Healthcare', 'Education', 'Entertainment', 'Bills', 'Other']

export const TransactionsPage: React.FC = () => {
  const [transactions, setTransactions] = useState<any[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [pages, setPages] = useState(1)
  const [search, setSearch] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [catFilter, setCatFilter] = useState('')
  const [loading, setLoading] = useState(true)

  // Add/Edit modal
  const [modalOpen, setModalOpen] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [form, setForm] = useState({
    type: 'expense',
    category: 'Food',
    description: '',
    merchant: '',
    amount: '',
    date: new Date().toISOString().slice(0, 10),
  })
  const [mlCatInfo, setMlCatInfo] = useState<{ category: string; confidence: number } | null>(null)
  const [saving, setSaving] = useState(false)

  // Receipt OCR modal
  const [receiptOpen, setReceiptOpen] = useState(false)
  const [receiptFile, setReceiptFile] = useState<File | null>(null)
  const [scanning, setScanning] = useState(false)
  const [scannedReceipt, setScannedReceipt] = useState<any>(null)
  const [confirmForm, setConfirmForm] = useState({
    merchant: '',
    date: new Date().toISOString().slice(0, 10),
    total_amount: '',
    tax_amount: '0',
    category: 'Food',
    description: '',
  })

  const fetchTransactions = async (targetPage = page) => {
    try {
      setLoading(true)
      const params = new URLSearchParams({
        page: String(targetPage),
        per_page: '12',
      })
      if (search.trim()) params.append('search', search.trim())
      if (typeFilter) params.append('type', typeFilter)
      if (catFilter) params.append('category', catFilter)
      const res = await apiClient.get(`/api/v1/transactions?${params.toString()}`)
      setTransactions(res.data.transactions || [])
      setTotal(res.data.total || 0)
      setPages(res.data.pages || 1)
    } catch (err) {
      console.error('Failed loading transactions:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchTransactions(1)
    setPage(1)
  }, [typeFilter, catFilter])

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    setPage(1)
    fetchTransactions(1)
  }

  const handleAutoCategorize = async () => {
    if (!form.description.trim() || form.type !== 'expense') return
    try {
      const res = await apiClient.post('/api/v1/ml/categorize', {
        description: form.description,
        merchant: form.merchant || undefined,
        amount: form.amount ? Number(form.amount) : undefined,
      })
      if (res.data.predicted_category) {
        setForm((f) => ({ ...f, category: res.data.predicted_category }))
        setMlCatInfo({
          category: res.data.predicted_category,
          confidence: res.data.confidence || 0,
        })
      }
    } catch {
      // ignore
    }
  }

  const openAddModal = () => {
    setEditingId(null)
    setMlCatInfo(null)
    setForm({
      type: 'expense',
      category: 'Food',
      description: '',
      merchant: '',
      amount: '',
      date: new Date().toISOString().slice(0, 10),
    })
    setModalOpen(true)
  }

  const openEditModal = (tx: any) => {
    setEditingId(tx.id)
    setMlCatInfo(null)
    setForm({
      type: tx.type,
      category: tx.category,
      description: tx.description,
      merchant: tx.merchant || '',
      amount: String(tx.amount),
      date: tx.date,
    })
    setModalOpen(true)
  }

  const handleSaveTransaction = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      const payload = {
        type: form.type,
        category: form.category,
        description: form.description,
        merchant: form.merchant || undefined,
        amount: parseFloat(form.amount),
        date: form.date,
      }
      if (editingId) {
        await apiClient.put(`/api/v1/transactions/${editingId}`, payload)
      } else {
        await apiClient.post('/api/v1/transactions', payload)
      }
      if (mlCatInfo && mlCatInfo.category !== form.category) {
        await apiClient.post('/api/v1/ml/categorize/feedback', {
          description: form.description,
          predicted_category: mlCatInfo.category,
          corrected_category: form.category,
        })
      }
      setModalOpen(false)
      fetchTransactions(page)
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to save transaction')
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (id: number) => {
    if (!window.confirm('Delete this transaction?')) return
    try {
      await apiClient.delete(`/api/v1/transactions/${id}`)
      fetchTransactions(page)
    } catch {
      alert('Failed to delete transaction')
    }
  }

  const handleScanReceipt = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!receiptFile) return
    setScanning(true)
    try {
      const fd = new FormData()
      fd.append('file', receiptFile)
      const res = await apiClient.post('/api/v1/receipts/scan', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      const r = res.data.receipt
      setScannedReceipt(res.data)
      setConfirmForm({
        merchant: r.merchant || 'Merchant',
        date: r.receipt_date || new Date().toISOString().slice(0, 10),
        total_amount: r.total_amount ? String(r.total_amount) : '',
        tax_amount: r.tax_amount ? String(r.tax_amount) : '0',
        category: r.predicted_category || 'Other',
        description: r.merchant ? `Receipt: ${r.merchant}` : 'Scanned Receipt',
      })
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Receipt scan failed')
    } finally {
      setScanning(false)
    }
  }

  const handleConfirmReceipt = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!scannedReceipt?.receipt?.id) return
    try {
      await apiClient.post(`/api/v1/receipts/${scannedReceipt.receipt.id}/confirm`, {
        merchant: confirmForm.merchant,
        date: confirmForm.date,
        total_amount: parseFloat(confirmForm.total_amount),
        tax_amount: parseFloat(confirmForm.tax_amount || '0'),
        category: confirmForm.category,
        description: confirmForm.description,
      })
      setReceiptOpen(false)
      setScannedReceipt(null)
      setReceiptFile(null)
      fetchTransactions(1)
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to confirm receipt')
    }
  }

  return (
    <AppLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Transactions</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Manage income & expenses with ML auto-categorization and OCR receipt scanning.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <button onClick={() => setReceiptOpen(true)} className="fs-btn-secondary text-sm">
              <Upload className="w-4 h-4" /> Scan Receipt (OCR)
            </button>
            <button onClick={openAddModal} className="fs-btn-primary text-sm">
              <Plus className="w-4 h-4" /> Add Transaction
            </button>
          </div>
        </div>

        {/* Filters */}
        <form onSubmit={handleSearchSubmit} className="fs-card grid grid-cols-1 sm:grid-cols-4 gap-3">
          <div className="relative sm:col-span-2">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
            <input
              type="text"
              placeholder="Search description, merchant, category..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="fs-input pl-10"
            />
          </div>
          <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="fs-input">
            <option value="">All Types</option>
            <option value="income">Income</option>
            <option value="expense">Expense</option>
          </select>
          <select value={catFilter} onChange={(e) => setCatFilter(e.target.value)} className="fs-input">
            <option value="">All Categories</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </form>

        {/* Table */}
        <div className="fs-card overflow-hidden p-0">
          {loading ? (
            <div className="p-8 text-center text-sm text-slate-500">Loading transactions...</div>
          ) : transactions.length === 0 ? (
            <div className="p-10 text-center text-sm text-slate-500">No transactions match your filters.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 dark:bg-navy-800/60 border-b border-slate-200 dark:border-slate-800 text-left text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-5 py-3.5">Date</th>
                    <th className="px-5 py-3.5">Description</th>
                    <th className="px-5 py-3.5">Category</th>
                    <th className="px-5 py-3.5">Amount</th>
                    <th className="px-5 py-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {transactions.map((tx) => (
                    <tr key={tx.id} className="hover:bg-slate-50/70 dark:hover:bg-navy-800/40">
                      <td className="px-5 py-3.5 whitespace-nowrap text-slate-500">{tx.date}</td>
                      <td className="px-5 py-3.5 font-medium">{tx.description}</td>
                      <td className="px-5 py-3.5">
                        <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-slate-100 dark:bg-slate-800">
                          {tx.category}
                        </span>
                      </td>
                      <td
                        className={`px-5 py-3.5 font-semibold whitespace-nowrap ${
                          tx.type === 'income' ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'
                        }`}
                      >
                        {tx.type === 'income' ? '+' : '-'}
                        {formatRupees(tx.amount)}
                      </td>
                      <td className="px-5 py-3.5 text-right whitespace-nowrap space-x-2">
                        <button
                          onClick={() => openEditModal(tx)}
                          className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500"
                          title="Edit"
                        >
                          <Pencil className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleDelete(tx.id)}
                          className="p-1.5 rounded-lg hover:bg-rose-50 dark:hover:bg-rose-950/40 text-rose-500"
                          title="Delete"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Pagination */}
          <div className="px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs text-slate-500">
            <span>Showing {transactions.length} of {total} transactions</span>
            <div className="flex items-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => { setPage(page - 1); fetchTransactions(page - 1) }}
                className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 disabled:opacity-40"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <span>Page {page} of {pages}</span>
              <button
                disabled={page >= pages}
                onClick={() => { setPage(page + 1); fetchTransactions(page + 1) }}
                className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 disabled:opacity-40"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Add/Edit Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-950/60 flex items-center justify-center p-4">
          <div className="fs-card w-full max-w-lg">
            <h2 className="text-lg font-bold mb-4">{editingId ? 'Edit Transaction' : 'Add Transaction'}</h2>
            <form onSubmit={handleSaveTransaction} className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <select
                  value={form.type}
                  onChange={(e) => setForm({ ...form, type: e.target.value })}
                  className="fs-input"
                >
                  <option value="expense">Expense</option>
                  <option value="income">Income</option>
                </select>
                <input
                  type="date"
                  required
                  value={form.date}
                  onChange={(e) => setForm({ ...form, date: e.target.value })}
                  className="fs-input"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1">Description</label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    required
                    placeholder="e.g. Swiggy dinner order"
                    value={form.description}
                    onChange={(e) => setForm({ ...form, description: e.target.value })}
                    className="fs-input"
                  />
                  {form.type === 'expense' && (
                    <button type="button" onClick={handleAutoCategorize} className="fs-btn-secondary shrink-0 text-xs">
                      <Sparkles className="w-3.5 h-3.5 text-primary-500" /> Auto-Categorize
                    </button>
                  )}
                </div>
                {mlCatInfo && (
                  <p className="text-xs text-primary-600 mt-1">
                    ML predicted <b>{mlCatInfo.category}</b> ({(mlCatInfo.confidence * 100).toFixed(0)}% confidence)
                  </p>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Category</label>
                  <select
                    value={form.category}
                    onChange={(e) => setForm({ ...form, category: e.target.value })}
                    className="fs-input"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Amount (₹)</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    required
                    value={form.amount}
                    onChange={(e) => setForm({ ...form, amount: e.target.value })}
                    className="fs-input"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setModalOpen(false)} className="fs-btn-secondary">Cancel</button>
                <button type="submit" disabled={saving} className="fs-btn-primary">
                  {saving ? 'Saving...' : 'Save Transaction'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Receipt OCR Modal */}
      {receiptOpen && (
        <div className="fixed inset-0 z-50 bg-slate-950/60 flex items-center justify-center p-4">
          <div className="fs-card w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <h2 className="text-lg font-bold mb-2">Smart Receipt Scanner (OpenCV + OCR)</h2>
            <p className="text-xs text-slate-500 mb-4">
              Upload a receipt image. Review extracted details and confirm before creating a transaction.
            </p>

            {!scannedReceipt ? (
              <form onSubmit={handleScanReceipt} className="space-y-4">
                <input
                  type="file"
                  accept="image/*"
                  required
                  onChange={(e) => setReceiptFile(e.target.files?.[0] || null)}
                  className="fs-input"
                />
                <div className="flex justify-end gap-2">
                  <button type="button" onClick={() => setReceiptOpen(false)} className="fs-btn-secondary">Cancel</button>
                  <button type="submit" disabled={scanning || !receiptFile} className="fs-btn-primary">
                    {scanning ? 'Scanning...' : 'Scan Receipt'}
                  </button>
                </div>
              </form>
            ) : (
              <form onSubmit={handleConfirmReceipt} className="space-y-3">
                <div className="p-3 rounded-xl bg-slate-50 dark:bg-navy-800 text-xs">
                  <p className="font-semibold">{scannedReceipt.message}</p>
                  <p className="text-slate-500 mt-1">
                    Engine: {scannedReceipt.receipt.ocr_engine} · Confidence: {(scannedReceipt.receipt.ocr_confidence * 100).toFixed(0)}%
                  </p>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold mb-1">Merchant</label>
                    <input
                      type="text"
                      required
                      value={confirmForm.merchant}
                      onChange={(e) => setConfirmForm({ ...confirmForm, merchant: e.target.value })}
                      className="fs-input"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold mb-1">Date</label>
                    <input
                      type="date"
                      required
                      value={confirmForm.date}
                      onChange={(e) => setConfirmForm({ ...confirmForm, date: e.target.value })}
                      className="fs-input"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold mb-1">Total Amount (₹)</label>
                    <input
                      type="number"
                      step="0.01"
                      required
                      value={confirmForm.total_amount}
                      onChange={(e) => setConfirmForm({ ...confirmForm, total_amount: e.target.value })}
                      className="fs-input"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold mb-1">Category (ML Predicted)</label>
                    <select
                      value={confirmForm.category}
                      onChange={(e) => setConfirmForm({ ...confirmForm, category: e.target.value })}
                      className="fs-input"
                    >
                      {CATEGORIES.map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => { setReceiptOpen(false); setScannedReceipt(null) }}
                    className="fs-btn-secondary"
                  >
                    Cancel
                  </button>
                  <button type="submit" className="fs-btn-primary">
                    <CheckCircle2 className="w-4 h-4" /> Confirm & Save Transaction
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </AppLayout>
  )
}

export default TransactionsPage
