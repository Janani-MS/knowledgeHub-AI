import { supabase } from './supabase'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'https://knowledgehub-ai-hzoy.onrender.com'
).replace(/\/+$/, '')

export class DocumentApiError extends Error {
  constructor(message, status = null) {
    super(message)
    this.name = 'DocumentApiError'
    this.status = status
  }
}

async function authenticatedRequest(path, options = {}) {
  const { data, error } = await supabase.auth.getSession()
  if (error || !data.session?.access_token) {
    throw new DocumentApiError('Your session is unavailable. Please sign in again.', 401)
  }

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: {
        ...options.headers,
        Authorization: `Bearer ${data.session.access_token}`,
      },
    })
  } catch {
    throw new DocumentApiError('The backend is temporarily unavailable. Please try again.')
  }

  if (response.status === 401) {
    throw new DocumentApiError(
      'Your session may have expired. Please sign out and sign in again.',
      401,
    )
  }
  if (!response.ok) {
    let detail = ''
    try {
      const body = await response.json()
      detail = typeof body.detail === 'string' ? body.detail : ''
    } catch {
      // Use the status-based message below when the response is not JSON.
    }
    throw new DocumentApiError(
      detail || (
        response.status >= 500
          ? `The backend is temporarily unavailable (${response.status}). Please try again.`
          : `The request failed (${response.status}). Please try again.`
      ),
      response.status,
    )
  }

  try {
    return await response.json()
  } catch {
    throw new DocumentApiError('The backend returned an invalid response. Please try again.')
  }
}

export async function listDocuments(limit = 50) {
  const result = await authenticatedRequest(`/documents?limit=${limit}`)
  if (!result || !Array.isArray(result.documents)) {
    throw new Error('The document list response was invalid. Please try again.')
  }
  return result.documents
}

export async function uploadDocument(file) {
  const formData = new FormData()
  formData.append('file', file)

  return authenticatedRequest('/documents/upload', {
    method: 'POST',
    body: formData,
  })
}

export async function deleteDocument(documentId) {
  return authenticatedRequest(`/documents/${encodeURIComponent(documentId)}`, {
    method: 'DELETE',
  })
}

export async function askQuestion(question) {
  let result
  try {
    result = await authenticatedRequest('/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, match_count: 5 }),
    })
  } catch (error) {
    if (error instanceof DocumentApiError && error.status === 400) {
      throw new Error('Please enter a question of up to 2,000 characters.', { cause: error })
    }
    if (error instanceof DocumentApiError && error.status >= 500) {
      throw new Error('Could not get an answer right now. Please try again.', { cause: error })
    }
    if (error instanceof DocumentApiError) throw error
    throw new Error('Could not connect. Please try again.', { cause: error })
  }

  if (
    !result || typeof result.answer !== 'string' || !Array.isArray(result.sources) ||
    !result.sources.every((source) =>
      source && typeof source.filename === 'string' &&
      (source.page_number === null || Number.isInteger(source.page_number)),
    )
  ) {
    throw new Error('The backend returned an invalid answer. Please try again.')
  }
  return result
}
