import { useCallback, useEffect, useRef, useState } from 'react'
import {
  BookOpen,
  ChevronDown,
  FileSearch,
  FileText,
  FolderOpen,
  LayoutDashboard,
  Lightbulb,
  ListChecks,
  Menu,
  MessageSquareText,
  Plus,
  Send,
  Sparkles,
  Upload,
  X,
} from 'lucide-react'
import AuthScreen from './AuthScreen.jsx'
import PasswordRecovery from './PasswordRecovery.jsx'
import { listDocuments, uploadDocument } from './lib/documentsApi'
import { supabase } from './lib/supabase'
import './App.css'

const recoveryFlag = 'knowledgehub-password-recovery'

// Subscribe before React mounts so an early recovery redirect cannot be missed.
const { data: { subscription: recoverySubscription } } = supabase.auth.onAuthStateChange(
  (event, currentSession) => {
    if (event === 'PASSWORD_RECOVERY' && currentSession?.user) {
      sessionStorage.setItem(recoveryFlag, 'true')
    }
  },
)

if (import.meta.hot) {
  import.meta.hot.dispose(() => recoverySubscription.unsubscribe())
}

const suggestions = [
  {
    icon: ListChecks,
    title: 'Summarize a document',
    question: 'Summarize the key points from my documents.',
    color: 'blue',
  },
  {
    icon: FileSearch,
    title: 'Find specific information',
    question: 'What are the main findings in my uploaded files?',
    color: 'violet',
  },
  {
    icon: Lightbulb,
    title: 'Explore new ideas',
    question: 'Help me identify the opportunities in my documents.',
    color: 'orange',
  },
]

function Brand() {
  return (
    <a className="brand" href="#" aria-label="KnowledgeHub AI home">
      <span className="brand-mark">
        <BookOpen size={22} strokeWidth={2.4} />
      </span>
      <span>
        KnowledgeHub
        <small>AI</small>
      </span>
    </a>
  )
}

function Sidebar({
  isOpen,
  onClose,
  documents,
  isLoadingDocuments,
  documentsError,
  isUploading,
  uploadMessage,
  onUploadFile,
}) {
  const fileInputRef = useRef(null)
  const recentDocuments = documents.slice(0, 3)

  const handleFileChange = (event) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (file) onUploadFile(file)
  }

  return (
    <>
      <aside className={`sidebar ${isOpen ? 'sidebar-open' : ''}`}>
        <div className="sidebar-heading">
          <Brand />
          <button className="icon-button close-sidebar" onClick={onClose} aria-label="Close menu">
            <X size={20} />
          </button>
        </div>

        <button className="new-chat-button" type="button">
          <Plus size={18} />
          <span>New chat</span>
        </button>

        <nav className="sidebar-nav" aria-label="Primary navigation">
          <p className="nav-label">Workspace</p>
          <a className="nav-item active" href="#">
            <LayoutDashboard size={18} />
            <span>Dashboard</span>
          </a>
          <a className="nav-item" href="#">
            <FolderOpen size={18} />
            <span>Document library</span>
            <span className="nav-count">
              {isLoadingDocuments || documentsError ? '…' : documents.length}
            </span>
          </a>

          <div className="recent-files">
            <p className="nav-label">Recent documents</p>
            {isLoadingDocuments ? (
              <p className="document-state">Loading documents...</p>
            ) : documentsError ? (
              <p className="document-state document-error" role="alert">{documentsError}</p>
            ) : recentDocuments.length ? (
              recentDocuments.map((document, index) => (
                <div className="file-item" key={document.id}>
                  <span className={`file-icon file-icon-${index + 1}`}>
                    <FileText size={16} />
                  </span>
                  <span className="file-name" title={document.filename}>
                    {document.filename}
                  </span>
                </div>
              ))
            ) : (
              <p className="document-state">No documents yet.</p>
            )}
          </div>
        </nav>

        <div className="sidebar-footer">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.txt"
            onChange={handleFileChange}
            disabled={isUploading}
            hidden
          />
          <button
            className="upload-button"
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={isUploading}
          >
            <Upload size={18} />
            {isUploading ? 'Uploading...' : 'Upload documents'}
          </button>
          <p>PDF or TXT · Up to 10 MB</p>
          {uploadMessage && (
            <p
              className={`upload-feedback ${uploadMessage.type}`}
              role={uploadMessage.type === 'error' ? 'alert' : 'status'}
            >
              {uploadMessage.text}
            </p>
          )}
        </div>
      </aside>
      {isOpen && <button className="sidebar-backdrop" onClick={onClose} aria-label="Close menu" />}
    </>
  )
}

function ProfileMenu({ user }) {
  const [isOpen, setIsOpen] = useState(false)
  const [isSigningOut, setIsSigningOut] = useState(false)
  const [signOutError, setSignOutError] = useState('')
  const email = user.email || ''
  const metadataName = user.user_metadata?.full_name || user.user_metadata?.name
  const displayName = typeof metadataName === 'string' && metadataName.trim()
    ? metadataName.trim()
    : email.split('@')[0] || 'Account'
  const initials = displayName
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase())
    .join('')

  const handleSignOut = async () => {
    setSignOutError('')
    setIsSigningOut(true)
    try {
      const { error } = await supabase.auth.signOut()
      if (error) setSignOutError('Could not sign out. Please try again.')
    } catch {
      setSignOutError('Could not sign out. Please try again.')
    } finally {
      setIsSigningOut(false)
    }
  }

  return (
    <div className="profile-menu">
      <button
        className="profile-button"
        type="button"
        onClick={() => setIsOpen((open) => !open)}
        aria-expanded={isOpen}
        aria-label={`Account menu for ${displayName}`}
      >
        <span className="avatar">{initials}</span>
        <span className="profile-copy">
          <strong>{displayName}</strong>
          <small>Personal workspace</small>
        </span>
        <ChevronDown size={16} className={isOpen ? 'chevron-open' : ''} />
      </button>
      {isOpen && (
        <div className="profile-dropdown">
          <p>{email}</p>
          <button type="button">Profile settings</button>
          <button type="button">Preferences</button>
          <button type="button" onClick={handleSignOut} disabled={isSigningOut}>
            {isSigningOut ? 'Signing out...' : 'Sign out'}
          </button>
          {signOutError && <p className="signout-error" role="alert">{signOutError}</p>}
        </div>
      )}
    </div>
  )
}

function TopBar({ onOpenSidebar, user }) {
  return (
    <header className="topbar">
      <div className="topbar-title">
        <button className="icon-button menu-button" onClick={onOpenSidebar} aria-label="Open menu">
          <Menu size={21} />
        </button>
        <div>
          <h1>Dashboard</h1>
          <p>Your knowledge, one conversation away.</p>
        </div>
      </div>
      <ProfileMenu user={user} />
    </header>
  )
}

function SuggestionCard({ suggestion, onSelect }) {
  const Icon = suggestion.icon

  return (
    <button className="suggestion-card" type="button" onClick={() => onSelect(suggestion.question)}>
      <span className={`suggestion-icon ${suggestion.color}`}>
        <Icon size={20} />
      </span>
      <span>
        <strong>{suggestion.title}</strong>
        <small>{suggestion.question}</small>
      </span>
      <span className="suggestion-arrow" aria-hidden="true">↗</span>
    </button>
  )
}

function ChatComposer({ question, onQuestionChange, onSubmit }) {
  const textareaRef = useRef(null)

  const handleChange = (event) => {
    onQuestionChange(event.target.value)
    event.target.style.height = 'auto'
    event.target.style.height = `${Math.min(event.target.scrollHeight, 140)}px`
  }

  const submit = (event) => {
    event.preventDefault()
    if (question.trim()) onSubmit()
  }

  return (
    <form className="chat-composer" onSubmit={submit}>
      <div className="composer-input-row">
        <MessageSquareText size={21} className="composer-icon" />
        <textarea
          ref={textareaRef}
          value={question}
          onChange={handleChange}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey) submit(event)
          }}
          rows="2"
          placeholder="Ask anything about your documents..."
          aria-label="Ask a question"
        />
      </div>
      <div className="composer-footer">
        <span>Answers are grounded in your uploaded documents</span>
        <button className="send-button" type="submit" disabled={!question.trim()}>
          <span>Send</span>
          <Send size={16} />
        </button>
      </div>
    </form>
  )
}

function Dashboard({ user }) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [question, setQuestion] = useState('')
  const [lastQuestion, setLastQuestion] = useState('')
  const [documents, setDocuments] = useState([])
  const [isLoadingDocuments, setIsLoadingDocuments] = useState(true)
  const [documentsError, setDocumentsError] = useState('')
  const [isUploading, setIsUploading] = useState(false)
  const [uploadMessage, setUploadMessage] = useState(null)

  const refreshDocuments = useCallback(async () => {
    setIsLoadingDocuments(true)
    setDocumentsError('')
    try {
      setDocuments(await listDocuments(50))
    } catch (error) {
      setDocumentsError(
        error instanceof Error ? error.message : 'Could not load your documents.',
      )
    } finally {
      setIsLoadingDocuments(false)
    }
  }, [])

  useEffect(() => {
    let isCurrent = true
    listDocuments(50)
      .then((loadedDocuments) => {
        if (isCurrent) setDocuments(loadedDocuments)
      })
      .catch((error) => {
        if (isCurrent) {
          setDocumentsError(
            error instanceof Error ? error.message : 'Could not load your documents.',
          )
        }
      })
      .finally(() => {
        if (isCurrent) setIsLoadingDocuments(false)
      })

    return () => {
      isCurrent = false
    }
  }, [user.id])

  const handleUploadFile = async (file) => {
    setUploadMessage(null)
    const extensionSeparator = file.name.lastIndexOf('.')
    const extension = extensionSeparator > 0
      ? file.name.slice(extensionSeparator + 1).toLowerCase()
      : ''
    if (!['pdf', 'txt'].includes(extension)) {
      setUploadMessage({ type: 'error', text: 'Choose a PDF or TXT file.' })
      return
    }
    if (file.size > 10 * 1024 * 1024) {
      setUploadMessage({ type: 'error', text: 'File exceeds the 10 MB limit.' })
      return
    }

    setIsUploading(true)
    try {
      const result = await uploadDocument(file)
      setUploadMessage({
        type: 'success',
        text: `${result.filename || file.name} uploaded successfully.`,
      })
      await refreshDocuments()
    } catch (error) {
      setUploadMessage({
        type: 'error',
        text: error instanceof Error ? error.message : 'Could not upload this file.',
      })
    } finally {
      setIsUploading(false)
    }
  }

  const selectSuggestion = (suggestedQuestion) => {
    setQuestion(suggestedQuestion)
  }

  const submitQuestion = () => {
    setLastQuestion(question.trim())
    setQuestion('')
  }

  return (
    <div className="app-shell">
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        documents={documents}
        isLoadingDocuments={isLoadingDocuments}
        documentsError={documentsError}
        isUploading={isUploading}
        uploadMessage={uploadMessage}
        onUploadFile={handleUploadFile}
      />

      <div className="main-shell">
        <TopBar onOpenSidebar={() => setSidebarOpen(true)} user={user} />

        <main className="dashboard">
          <section className="welcome-section" aria-labelledby="welcome-title">
            <div className="welcome-badge">
              <Sparkles size={15} />
              Your AI-powered knowledge workspace
            </div>
            <h2 id="welcome-title">What would you like to know?</h2>
            <p>
              Upload your documents, ask questions, and uncover useful insights
              with answers backed by your own knowledge.
            </p>
          </section>

          <section className="chat-panel" aria-label="Ask KnowledgeHub AI">
            <ChatComposer
              question={question}
              onQuestionChange={setQuestion}
              onSubmit={submitQuestion}
            />
            {lastQuestion && (
              <div className="question-preview" role="status">
                <span className="preview-label">Ready to ask</span>
                <p>{lastQuestion}</p>
                <small>Backend connection coming soon</small>
              </div>
            )}
          </section>

          <section className="suggestions-section" aria-labelledby="suggestions-title">
            <div className="section-heading">
              <h3 id="suggestions-title">Try asking</h3>
              <p>A few ideas to get you started</p>
            </div>
            <div className="suggestions-grid">
              {suggestions.map((suggestion) => (
                <SuggestionCard
                  key={suggestion.title}
                  suggestion={suggestion}
                  onSelect={selectSuggestion}
                />
              ))}
            </div>
          </section>

          <footer className="dashboard-footer">
            <span>Private by design. Your documents stay in your workspace.</span>
          </footer>
        </main>
      </div>
    </div>
  )
}

function App() {
  const [session, setSession] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isRecovering, setIsRecovering] = useState(
    () => sessionStorage.getItem(recoveryFlag) === 'true',
  )

  useEffect(() => {
    const { data: { subscription } } = supabase.auth.onAuthStateChange(
      (event, currentSession) => {
        setSession(currentSession)
        if (event === 'PASSWORD_RECOVERY' && currentSession?.user) {
          sessionStorage.setItem(recoveryFlag, 'true')
          setIsRecovering(true)
        } else if (event === 'INITIAL_SESSION' && currentSession) {
          setIsRecovering(sessionStorage.getItem(recoveryFlag) === 'true')
        } else if (event === 'SIGNED_OUT' || (event === 'INITIAL_SESSION' && !currentSession)) {
          sessionStorage.removeItem(recoveryFlag)
          setIsRecovering(false)
        }
        setIsLoading(false)
      },
    )

    return () => subscription.unsubscribe()
  }, [])

  if (isLoading) {
    return <main className="session-loading" role="status">Loading your workspace...</main>
  }

  if (isRecovering && session?.user) {
    return <PasswordRecovery brand={<Brand />} />
  }

  return session?.user
    ? <Dashboard user={session.user} />
    : <AuthScreen brand={<Brand />} />
}

export default App
