import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Download, Trash2 } from 'lucide-react'
import AppLayout from '../layout/AppLayout'
import { useTheme } from '../context/ThemeContext'
import apiClient from '../services/apiClient'

export const SettingsPage: React.FC = () => {
  const navigate = useNavigate()
  const { theme, toggleTheme } = useTheme()
  const [profile, setProfile] = useState({ first_name: '', last_name: '', email: '', phone: '' })
  const [passwords, setPasswords] = useState({ current_password: '', new_password: '' })
  const [prefs, setPrefs] = useState({
    monthly_savings_target_pct: 20,
    anomaly_alerts_enabled: true,
    budget_alerts_enabled: true,
    subscription_alerts_enabled: true,
  })
  const [msg, setMsg] = useState('')

  useEffect(() => {
    const load = async () => {
      const [meRes, prefRes] = await Promise.all([
        apiClient.get('/api/v1/auth/me'),
        apiClient.get('/api/v1/auth/preferences'),
      ])
      setProfile({
        first_name: meRes.data.first_name || '',
        last_name: meRes.data.last_name || '',
        email: meRes.data.email || '',
        phone: meRes.data.phone || '',
      })
      setPrefs(prefRes.data)
    }
    load().catch(() => {})
  }, [])

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault()
    await apiClient.put('/api/v1/auth/profile', {
      first_name: profile.first_name,
      last_name: profile.last_name,
      phone: profile.phone,
    })
    setMsg('Profile updated successfully.')
  }

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await apiClient.post('/api/v1/auth/change-password', passwords)
      setPasswords({ current_password: '', new_password: '' })
      setMsg('Password changed successfully.')
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to change password')
    }
  }

  const savePrefs = async () => {
    await apiClient.put('/api/v1/auth/preferences', prefs)
    setMsg('Preferences saved.')
  }

  const exportAllData = async () => {
    const res = await apiClient.get('/api/v1/auth/export-data', { responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([res.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', 'finsage_account_export.json')
    document.body.appendChild(link)
    link.click()
    link.remove()
  }

  const deleteAccount = async () => {
    if (!window.confirm('Permanently delete your account and all financial data? This cannot be undone.')) return
    await apiClient.delete('/api/v1/auth/account')
    localStorage.removeItem('authToken')
    navigate('/login')
  }

  return (
    <AppLayout>
      <div className="max-w-3xl space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Profile &amp; Settings</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Manage your FinSage AI profile, security, theme, notifications, and data.
          </p>
        </div>

        {msg && (
          <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-sm">
            {msg}
          </div>
        )}

        <form onSubmit={saveProfile} className="fs-card space-y-4">
          <h2 className="text-base font-bold">Personal Information</h2>
          <div className="grid sm:grid-cols-2 gap-3">
            <input
              type="text"
              placeholder="First Name"
              value={profile.first_name}
              onChange={(e) => setProfile({ ...profile, first_name: e.target.value })}
              className="fs-input"
            />
            <input
              type="text"
              placeholder="Last Name"
              value={profile.last_name}
              onChange={(e) => setProfile({ ...profile, last_name: e.target.value })}
              className="fs-input"
            />
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <input type="email" disabled value={profile.email} className="fs-input opacity-70" />
            <input
              type="tel"
              placeholder="Phone"
              value={profile.phone}
              onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
              className="fs-input"
            />
          </div>
          <button type="submit" className="fs-btn-primary text-sm">Save Profile</button>
        </form>

        <form onSubmit={changePassword} className="fs-card space-y-4">
          <h2 className="text-base font-bold">Change Password</h2>
          <div className="grid sm:grid-cols-2 gap-3">
            <input
              type="password"
              required
              placeholder="Current Password"
              value={passwords.current_password}
              onChange={(e) => setPasswords({ ...passwords, current_password: e.target.value })}
              className="fs-input"
            />
            <input
              type="password"
              required
              minLength={6}
              placeholder="New Password"
              value={passwords.new_password}
              onChange={(e) => setPasswords({ ...passwords, new_password: e.target.value })}
              className="fs-input"
            />
          </div>
          <button type="submit" className="fs-btn-secondary text-sm">Update Password</button>
        </form>

        <div className="fs-card space-y-4">
          <h2 className="text-base font-bold">Appearance &amp; Notifications</h2>
          <div className="flex items-center justify-between text-sm">
            <span>Theme Mode ({theme})</span>
            <button type="button" onClick={toggleTheme} className="fs-btn-secondary text-xs">
              Switch to {theme === 'dark' ? 'Light' : 'Dark'}
            </button>
          </div>
          <label className="flex items-center justify-between text-sm">
            <span>Anomaly Alerts</span>
            <input
              type="checkbox"
              checked={prefs.anomaly_alerts_enabled}
              onChange={(e) => setPrefs({ ...prefs, anomaly_alerts_enabled: e.target.checked })}
            />
          </label>
          <label className="flex items-center justify-between text-sm">
            <span>Budget Threshold Alerts</span>
            <input
              type="checkbox"
              checked={prefs.budget_alerts_enabled}
              onChange={(e) => setPrefs({ ...prefs, budget_alerts_enabled: e.target.checked })}
            />
          </label>
          <button type="button" onClick={savePrefs} className="fs-btn-primary text-sm">Save Preferences</button>
        </div>

        <div className="fs-card flex flex-wrap items-center justify-between gap-4 border-rose-200 dark:border-rose-900/40">
          <button type="button" onClick={exportAllData} className="fs-btn-secondary text-sm">
            <Download className="w-4 h-4" /> Export Account Data (JSON)
          </button>
          <button
            type="button"
            onClick={deleteAccount}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-sm font-semibold"
          >
            <Trash2 className="w-4 h-4" /> Delete Account
          </button>
        </div>
      </div>
    </AppLayout>
  )
}

export default SettingsPage
