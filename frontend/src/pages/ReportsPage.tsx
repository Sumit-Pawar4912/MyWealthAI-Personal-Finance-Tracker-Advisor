import React, { useEffect, useState } from 'react'
import { Download, FileText } from 'lucide-react'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'
import { formatRupees } from '../utils/currency'

export const ReportsPage: React.FC = () => {
  const [mode, setMode] = useState<'monthly' | 'annual'>('monthly')
  const [month, setMonth] = useState(() => new Date().toISOString().slice(0, 7))
  const [year, setYear] = useState(() => String(new Date().getFullYear()))
  const [report, setReport] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const load = async () => {
      try {
        setLoading(true)
        const url = mode === 'monthly' ? `/api/v1/reports/monthly?month=${month}` : `/api/v1/reports/annual?year=${year}`
        const res = await apiClient.get(url)
        setReport(res.data)
      } catch (err) {
        console.error(err)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [mode, month, year])

  const handleDownload = async (fmt: 'csv' | 'pdf') => {
    const query = mode === 'monthly' ? `format=${fmt}&month=${month}` : `format=${fmt}&year=${year}`
    const res = await apiClient.get(`/api/v1/reports/export?${query}`, { responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([res.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `finsage_ai_report_${mode === 'monthly' ? month : year}.${fmt}`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  }

  return (
    <AppLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Financial Reports</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Monthly, annual, and category-wise summaries with CSV &amp; FinSage AI PDF export.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => handleDownload('csv')} className="fs-btn-secondary text-xs">
              <Download className="w-4 h-4" /> Export CSV
            </button>
            <button onClick={() => handleDownload('pdf')} className="fs-btn-primary text-xs">
              <FileText className="w-4 h-4" /> Export PDF
            </button>
          </div>
        </div>

        <div className="fs-card flex flex-wrap items-center gap-3">
          <button
            onClick={() => setMode('monthly')}
            className={mode === 'monthly' ? 'fs-btn-primary text-xs' : 'fs-btn-secondary text-xs'}
          >
            Monthly
          </button>
          <button
            onClick={() => setMode('annual')}
            className={mode === 'annual' ? 'fs-btn-primary text-xs' : 'fs-btn-secondary text-xs'}
          >
            Annual
          </button>
          {mode === 'monthly' ? (
            <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} className="fs-input w-auto" />
          ) : (
            <input
              type="number"
              min="2000"
              max="2100"
              value={year}
              onChange={(e) => setYear(e.target.value)}
              className="fs-input w-28"
            />
          )}
        </div>

        {loading ? (
          <div className="fs-card h-32 animate-pulse" />
        ) : (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="fs-card">
                <p className="text-xs uppercase text-slate-500 font-semibold">Income</p>
                <p className="text-xl font-bold text-emerald-600 mt-1">{formatRupees(report?.summary?.income)}</p>
              </div>
              <div className="fs-card">
                <p className="text-xs uppercase text-slate-500 font-semibold">Expenses</p>
                <p className="text-xl font-bold text-rose-600 mt-1">{formatRupees(report?.summary?.expense)}</p>
              </div>
              <div className="fs-card">
                <p className="text-xs uppercase text-slate-500 font-semibold">Net Savings</p>
                <p className="text-xl font-bold mt-1">{formatRupees(report?.summary?.savings)}</p>
              </div>
              <div className="fs-card">
                <p className="text-xs uppercase text-slate-500 font-semibold">Savings Rate</p>
                <p className="text-xl font-bold mt-1">{report?.summary?.savings_rate ?? 0}%</p>
              </div>
            </div>

            <div className="fs-card">
              <h2 className="text-base font-bold mb-4">Category Breakdown</h2>
              {Object.keys(report?.categories || {}).length === 0 ? (
                <p className="text-sm text-slate-500">No expense transactions in this period.</p>
              ) : (
                <div className="space-y-2">
                  {Object.entries(report.categories).map(([cat, amt]: [string, any]) => (
                    <div key={cat} className="flex justify-between text-sm py-1.5 border-b border-slate-100 dark:border-slate-800">
                      <span>{cat}</span>
                      <span className="font-semibold">{formatRupees(amt)}</span>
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

export default ReportsPage
