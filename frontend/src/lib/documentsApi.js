import { supabase } from './supabase'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'https://knowledgehub-ai-hzoy.onrender.com'
).replace(/\/+$/, '')

async function authenticatedRequest(path, options = {}) {
  const { data, error } = await supabase.auth.getSession()
  if (error || !data.session?.access_token) {
    throw new Error('Your session is unavailable. Please sign in again.')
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
    throw new Error('The backend is temporarily unavailable. Please try again.')
  }

  if (response.status === 401) {
    throw new Error('Your session may have expired. Please sign out and sign in again.')
  }
  if (!response.ok) {
    let detail = ''
    try {
      const body = await response.json()
      detail = typeof body.detail === 'string' ? body.detail : ''
    } catch {
      // Use the status-based message below when the response is not JSON.
    }
    throw new Error(
      detail || (
        response.status >= 500
          ? `The backend is temporarily unavailable (${response.status}). Please try again.`
          : `The request failed (${response.status}). Please try again.`
      ),
    )
  }

  try {
    return await response.json()
  } catch {
    throw new Error('The backend returned an invalid response. Please try again.')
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
