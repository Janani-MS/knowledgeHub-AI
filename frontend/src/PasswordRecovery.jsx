import { useState } from 'react'
import { LockKeyhole } from 'lucide-react'
import { supabase } from './lib/supabase'
import './Auth.css'

function PasswordRecovery({ brand }) {
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isComplete, setIsComplete] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  const handleSubmit = async (event) => {
    event.preventDefault()
    setErrorMessage('')
    if (password.length < 8) {
      setErrorMessage('Your new password must be at least 8 characters.')
      return
    }
    if (password !== confirmation) {
      setErrorMessage('Passwords do not match.')
      return
    }

    setIsSubmitting(true)
    try {
      const { error } = await supabase.auth.updateUser({ password })
      if (error) {
        setErrorMessage(error.message || 'Could not update your password.')
      } else {
        setPassword('')
        setConfirmation('')
        setIsComplete(true)
      }
    } catch {
      setErrorMessage('Unable to connect. Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const returnToSignIn = async () => {
    setErrorMessage('')
    setIsSubmitting(true)
    try {
      const { error } = await supabase.auth.signOut({ scope: 'local' })
      if (error) setErrorMessage('Could not sign out. Please try again.')
    } catch {
      setErrorMessage('Could not sign out. Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-content">
        <div className="auth-brand">{brand}</div>
        <section className="auth-card" aria-labelledby="recovery-title">
          <div className="auth-heading">
            <p className="auth-eyebrow">YOUR KNOWLEDGE WORKSPACE</p>
            <h1 id="recovery-title">Choose a new password</h1>
            <p>Use at least 8 characters for your new password.</p>
          </div>

          {!isComplete && (
            <form className="auth-form" onSubmit={handleSubmit} noValidate>
              <label htmlFor="new-password">New password</label>
              <div className="auth-input">
                <LockKeyhole size={18} aria-hidden="true" />
                <input
                  id="new-password"
                  type="password"
                  autoComplete="new-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  disabled={isSubmitting}
                  required
                />
              </div>
              <label htmlFor="confirm-password">Confirm new password</label>
              <div className="auth-input">
                <LockKeyhole size={18} aria-hidden="true" />
                <input
                  id="confirm-password"
                  type="password"
                  autoComplete="new-password"
                  value={confirmation}
                  onChange={(event) => setConfirmation(event.target.value)}
                  disabled={isSubmitting}
                  required
                />
              </div>
              {errorMessage && <p className="auth-message auth-error" role="alert">{errorMessage}</p>}
              <button className="auth-submit" type="submit" disabled={isSubmitting}>
                {isSubmitting ? 'Please wait...' : 'Update password'}
              </button>
            </form>
          )}

          {isComplete && (
            <div className="recovery-result">
              <p className="auth-message auth-status" role="status">
                Your password has been updated. Sign in with your new password.
              </p>
              {errorMessage && <p className="auth-message auth-error" role="alert">{errorMessage}</p>}
            </div>
          )}
          <p className="auth-switch">
            <button type="button" onClick={returnToSignIn} disabled={isSubmitting}>
              {isSubmitting ? 'Please wait...' : 'Return to sign in'}
            </button>
          </p>
        </section>
        <p className="auth-footer">Your knowledge, one conversation away.</p>
      </div>
    </main>
  )
}

export default PasswordRecovery
