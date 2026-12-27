import { useRef, useState } from 'react'
import { ArrowRight, LockKeyhole, Mail } from 'lucide-react'
import { supabase } from './lib/supabase'
import './Auth.css'

function AuthScreen({ brand }) {
  const [mode, setMode] = useState('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState(() => {
    const params = new URLSearchParams(window.location.hash.slice(1))
    return params.has('error') || params.has('error_code')
      ? 'The authentication link could not be verified. Please request a new one.'
      : ''
  })
  const [statusMessage, setStatusMessage] = useState('')
  const emailRef = useRef(null)
  const isSignUp = mode === 'signup'
  const isForgotPassword = mode === 'forgot'

  const switchMode = (nextMode) => {
    setMode(nextMode)
    setPassword('')
    setErrorMessage('')
    setStatusMessage('')
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setErrorMessage('')
    setStatusMessage('')

    if (!email.trim() || (!isForgotPassword && !password.trim())) {
      setErrorMessage(
        isForgotPassword
          ? 'Enter your email address.'
          : 'Enter your email address and password.',
      )
      return
    }
    if (!emailRef.current.validity.valid) {
      setErrorMessage('Enter a valid email address.')
      return
    }

    setIsSubmitting(true)
    try {
      if (isForgotPassword) {
        const { error } = await supabase.auth.resetPasswordForEmail(email.trim(), {
          redirectTo: window.location.origin,
        })
        if (error) {
          setErrorMessage(error.message || 'Could not send the recovery email.')
        } else {
          setStatusMessage(
            'If an account exists for this email, check your inbox for a recovery link.',
          )
        }
        return
      }

      const credentials = { email: email.trim(), password }
      const { data, error } = isSignUp
        ? await supabase.auth.signUp(credentials)
        : await supabase.auth.signInWithPassword(credentials)

      if (error) {
        setErrorMessage(error.message || 'Authentication failed. Please try again.')
      } else if (isSignUp && !data.session) {
        setPassword('')
        setStatusMessage(
          'Check your email for a verification link, then sign in.',
        )
      } else if (!data.session) {
        setErrorMessage('Sign in failed. Please try again.')
      }
    } catch {
      setErrorMessage('Unable to connect. Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-content">
        <div className="auth-brand">{brand}</div>
        <section className="auth-card" aria-labelledby="auth-title">
          <div className="auth-heading">
            <p className="auth-eyebrow">YOUR KNOWLEDGE WORKSPACE</p>
            <h1 id="auth-title">
              {isForgotPassword ? 'Reset your password' : isSignUp ? 'Create your account' : 'Welcome back'}
            </h1>
            <p>
              {isForgotPassword
                ? 'Enter your email and we’ll send you a recovery link.'
                : isSignUp
                ? 'Get started with a workspace for your documents and ideas.'
                : 'Sign in to pick up where you left off.'}
            </p>
          </div>

          <form className="auth-form" onSubmit={handleSubmit} noValidate>
            <label htmlFor="auth-email">Email address</label>
            <div className="auth-input">
              <Mail size={18} aria-hidden="true" />
              <input
                ref={emailRef}
                id="auth-email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                disabled={isSubmitting}
                required
              />
            </div>

            {!isForgotPassword && (
              <>
                <label htmlFor="auth-password">Password</label>
                <div className="auth-input">
                  <LockKeyhole size={18} aria-hidden="true" />
                  <input
                    id="auth-password"
                    type="password"
                    autoComplete={isSignUp ? 'new-password' : 'current-password'}
                    placeholder="Enter your password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    disabled={isSubmitting}
                    required
                  />
                </div>
                {!isSignUp && (
                  <button
                    className="auth-link forgot-password"
                    type="button"
                    onClick={() => switchMode('forgot')}
                    disabled={isSubmitting}
                  >
                    Forgot password?
                  </button>
                )}
              </>
            )}

            {errorMessage && <p className="auth-message auth-error" role="alert">{errorMessage}</p>}
            {statusMessage && <p className="auth-message auth-status" role="status">{statusMessage}</p>}

            <button className="auth-submit" type="submit" disabled={isSubmitting}>
              {isSubmitting
                ? 'Please wait...'
                : isForgotPassword ? 'Send recovery link' : isSignUp ? 'Create account' : 'Sign in'}
              {!isSubmitting && <ArrowRight size={18} aria-hidden="true" />}
            </button>
          </form>

          <p className="auth-switch">
            {isForgotPassword ? 'Remember your password?' : isSignUp ? 'Already have an account?' : 'New to KnowledgeHub AI?'}{' '}
            <button
              type="button"
              onClick={() => switchMode(isSignUp || isForgotPassword ? 'login' : 'signup')}
              disabled={isSubmitting}
            >
              {isSignUp || isForgotPassword ? 'Sign in' : 'Create an account'}
            </button>
          </p>
        </section>
        <p className="auth-footer">Your knowledge, one conversation away.</p>
      </div>
    </main>
  )
}

export default AuthScreen
