import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { FinSageLogo } from '../components/FinSageLogo'
import apiClient from '../services/apiClient'

export const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      const res = await apiClient.post('/api/v1/auth/forgot-password', { email })
      setMessage(res.data.message)
    } catch {
      setMessage('Unable to process request right now.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-navy-950 px-4">
      <div className="w-full max-w-md fs-card shadow-card-lg">
        <div className="text-center mb-6">
          <div className="flex justify-center mb-3">
            <FinSageLogo size={38} />
          </div>
          <h1 className="text-2xl font-bold">Reset Password</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Enter your account email to request a password reset
          </p>
        </div>

        {message && (
          <div className="mb-4 p-3 rounded-xl bg-primary-50 dark:bg-primary-950/40 border border-primary-200 dark:border-primary-800 text-primary-800 dark:text-primary-200 text-sm">
            {message}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Email Address</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="fs-input"
              placeholder="you@example.com"
            />
          </div>
          <button type="submit" disabled={loading} className="fs-btn-primary w-full">
            {loading ? 'Submitting...' : 'Request Reset'}
          </button>
        </form>

        <p className="mt-6 text-center text-sm">
          <Link to="/login" className="text-primary-600 font-semibold hover:underline">
            Back to Sign In
          </Link>
        </p>
      </div>
    </div>
  )
}

export default ForgotPasswordPage
