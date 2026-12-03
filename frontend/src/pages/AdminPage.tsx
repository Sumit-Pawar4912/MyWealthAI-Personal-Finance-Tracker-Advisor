import React, { useEffect, useState } from 'react'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'
import { formatRupees } from '../utils/currency'

export const AdminPage: React.FC = () => {
  const [stats, setStats] = useState<any>(null)
  const [users, setUsers] = useState<any[]>([])
  const [error, setError] = useState('')

  const load = async () => {
    try {
      const [sRes, uRes] = await Promise.all([
        apiClient.get('/api/v1/admin/stats'),
        apiClient.get('/api/v1/admin/users?per_page=100'),
      ])
      setStats(sRes.data)
      setUsers(uRes.data.users || [])
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Admin access required')
    }
  }

  useEffect(() => { load() }, [])

  return (
    <AppLayout>
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Admin Panel</h1>
        {error ? (
          <div className="fs-card text-rose-600">{error}</div>
        ) : (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="fs-card"><p className="text-xs text-slate-500">Users</p><p className="text-2xl font-bold">{stats?.total_users ?? 0}</p></div>
              <div className="fs-card"><p className="text-xs text-slate-500">Transactions</p><p className="text-2xl font-bold">{stats?.total_transactions ?? 0}</p></div>
              <div className="fs-card"><p className="text-xs text-slate-500">Total Income</p><p className="text-2xl font-bold text-emerald-600">{formatRupees(stats?.total_income)}</p></div>
              <div className="fs-card"><p className="text-xs text-slate-500">Total Expenses</p><p className="text-2xl font-bold text-rose-600">{formatRupees(stats?.total_expenses)}</p></div>
            </div>

            <div className="fs-card overflow-x-auto p-0">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 dark:bg-navy-800 text-left text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">ID</th>
                    <th className="px-4 py-3">Email</th>
                    <th className="px-4 py-3">Name</th>
                    <th className="px-4 py-3">Role</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="px-4 py-3">{u.id}</td>
                      <td className="px-4 py-3">{u.email}</td>
                      <td className="px-4 py-3">{u.first_name} {u.last_name}</td>
                      <td className="px-4 py-3">{u.is_admin ? 'Admin' : 'User'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </AppLayout>
  )
}

export default AdminPage
