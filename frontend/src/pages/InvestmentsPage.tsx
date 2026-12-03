import React, { useEffect, useState } from 'react'
import { TrendingUp, BookOpen } from 'lucide-react'
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'
import { formatRupees } from '../utils/currency'

export const InvestmentsPage: React.FC = () => {
  const [calcType, setCalcType] = useState<'sip' | 'lumpsum' | 'compound' | 'goal'>('sip')
  const [monthly, setMonthly] = useState('5000')
  const [principal, setPrincipal] = useState('100000')
  const [target, setTarget] = useState('1000000')
  const [rate, setRate] = useState('12')
  const [years, setYears] = useState('10')
  const [result, setResult] = useState<any>(null)
  const [topics, setTopics] = useState<any[]>([])

  const runCalc = async (e?: React.FormEvent) => {
    e?.preventDefault()
    try {
      const payload: any = {
        calc_type: calcType,
        annual_rate_pct: parseFloat(rate),
        years: parseInt(years, 10),
      }
      if (calcType === 'sip') payload.monthly_investment = parseFloat(monthly)
      else if (calcType === 'goal') payload.target_amount = parseFloat(target)
      else payload.principal = parseFloat(principal)

      const res = await apiClient.post('/api/v1/investments/calculate', payload)
      setResult(res.data)
    } catch (err) {
      console.error(err)
    }
  }

  useEffect(() => {
    runCalc()
    apiClient.get('/api/v1/investments/resources').then((r) => setTopics(r.data.topics || [])).catch(() => {})
  }, [])

  return (
    <AppLayout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Investment &amp; SIP Learning</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Interactive wealth calculators and financial literacy resources (illustrative estimates only).
          </p>
        </div>

        <div className="grid lg:grid-cols-3 gap-6">
          <form onSubmit={runCalc} className="fs-card space-y-4">
            <h2 className="text-base font-bold flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-primary-600" /> Calculator
            </h2>
            <div>
              <label className="block text-xs font-semibold mb-1">Calculator Type</label>
              <select value={calcType} onChange={(e) => setCalcType(e.target.value as any)} className="fs-input">
                <option value="sip">Monthly SIP</option>
                <option value="lumpsum">Lump-Sum</option>
                <option value="compound">Compound Interest</option>
                <option value="goal">Goal SIP</option>
              </select>
            </div>

            {calcType === 'sip' && (
              <div>
                <label className="block text-xs font-semibold mb-1">Monthly Investment (₹)</label>
                <input type="number" min="100" value={monthly} onChange={(e) => setMonthly(e.target.value)} className="fs-input" />
              </div>
            )}
            {(calcType === 'lumpsum' || calcType === 'compound') && (
              <div>
                <label className="block text-xs font-semibold mb-1">Principal (₹)</label>
                <input type="number" min="100" value={principal} onChange={(e) => setPrincipal(e.target.value)} className="fs-input" />
              </div>
            )}
            {calcType === 'goal' && (
              <div>
                <label className="block text-xs font-semibold mb-1">Target Corpus (₹)</label>
                <input type="number" min="1000" value={target} onChange={(e) => setTarget(e.target.value)} className="fs-input" />
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Expected Return (% p.a.)</label>
                <input type="number" step="0.5" min="1" max="50" value={rate} onChange={(e) => setRate(e.target.value)} className="fs-input" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Horizon (Years)</label>
                <input type="number" min="1" max="50" value={years} onChange={(e) => setYears(e.target.value)} className="fs-input" />
              </div>
            </div>
            <button type="submit" className="fs-btn-primary w-full">Calculate</button>
          </form>

          <div className="fs-card lg:col-span-2 space-y-4">
            {result && (
              <>
                <div className="grid grid-cols-3 gap-3">
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-navy-800">
                    <p className="text-xs text-slate-500">Total Invested</p>
                    <p className="text-lg font-bold">{formatRupees(result.total_invested)}</p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-navy-800">
                    <p className="text-xs text-slate-500">Est. Gains</p>
                    <p className="text-lg font-bold text-emerald-600">{formatRupees(result.estimated_gains)}</p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-navy-800">
                    <p className="text-xs text-slate-500">
                      {result.required_monthly_sip ? 'Required Monthly SIP' : 'Est. Future Value'}
                    </p>
                    <p className="text-lg font-bold text-primary-600">
                      {formatRupees(result.required_monthly_sip || result.estimated_value)}
                    </p>
                  </div>
                </div>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={result.yearly_schedule || []}>
                      <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                      <XAxis dataKey="year" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(v: any) => formatRupees(Number(v))} />
                      <Area type="monotone" dataKey="invested" name="Invested" stroke="#64748B" fill="#64748B" fillOpacity={0.15} />
                      <Area type="monotone" dataKey="estimated_value" name="Estimated Value" stroke="#2563EB" fill="#2563EB" fillOpacity={0.25} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
                <p className="text-[11px] text-slate-500">{result.disclaimer}</p>
              </>
            )}
          </div>
        </div>

        <div className="fs-card">
          <h2 className="text-base font-bold flex items-center gap-2 mb-4">
            <BookOpen className="w-4 h-4 text-indigo-500" /> Financial Literacy Guides
          </h2>
          <div className="grid md:grid-cols-2 gap-4">
            {topics.map((t) => (
              <div key={t.id} className="p-4 rounded-xl border border-slate-200 dark:border-slate-800">
                <span className="text-[11px] font-semibold uppercase text-primary-600">{t.level}</span>
                <h3 className="font-bold text-sm mt-1">{t.title}</h3>
                <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">{t.summary}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppLayout>
  )
}

export default InvestmentsPage
