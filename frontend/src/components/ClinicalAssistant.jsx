import { useEffect, useRef, useState } from 'react'
import { Send, Square, Trash2 } from 'lucide-react'
import api from '../services/api'

const DEFAULT_SUGGESTIONS = ['Summarise patient history', 'Are there any recorded allergies?']

// With a text response type, API errors arrive as a JSON string.
function errorDetail(error) {
  const body = error.response?.data
  try {
    const detail = JSON.parse(body).detail
    if (typeof detail === 'string') return detail
  } catch { /* not JSON */ }
  return 'Could not reach the local clinical assistant.'
}

export default function ClinicalAssistant({ patientId, patientName, record }) {
  const [suggestions, setSuggestions] = useState(DEFAULT_SUGGESTIONS)
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const abort = useRef(null)
  const list = useRef(null)

  useEffect(() => () => abort.current?.abort(), [])
  // Suggested questions follow the record, so they are fetched again when it is reloaded.
  useEffect(() => {
    let active = true
    api.get(`/ai/patients/${patientId}/suggested-questions`)
      .then((response) => { if (active && response.data.questions?.length) setSuggestions(response.data.questions) })
      .catch(() => {})
    return () => { active = false }
  }, [patientId, record])
  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight
  }, [messages])

  const updateLast = (changes) => setMessages((current) => current.map((item, index) => (
    index === current.length - 1 ? { ...item, ...changes } : item
  )))

  async function ask(text) {
    const asked = text.trim()
    if (asked.length < 2 || busy) return
    const history = messages
      .filter((item) => item.answer && !item.error)
      .slice(-6)
      .map((item) => ({ question: item.question, answer: item.answer.slice(0, 8000) }))
    const controller = new AbortController()
    abort.current = controller
    setBusy(true)
    setQuestion('')
    setMessages((current) => [...current, { question: asked, answer: '' }])
    try {
      const result = await api.post(`/ai/patients/${patientId}/assistant`, { question: asked, history }, {
        responseType: 'text',
        signal: controller.signal,
        onDownloadProgress: (progress) => {
          const request = progress.event?.target
          if (request?.status === 200) updateLast({ answer: request.responseText })
        },
      })
      updateLast({ answer: result.data.trim() || 'The model returned no answer. Please ask again.', error: !result.data.trim() })
    } catch (e) {
      if (controller.signal.aborted) {
        setMessages((current) => current.map((item, index) => (
          index === current.length - 1 ? { ...item, answer: `${item.answer} [Stopped]`.trim(), error: true } : item
        )))
      } else {
        updateLast({ answer: `Assistant unavailable: ${errorDetail(e)}`, error: true })
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="patient-assistant-panel">
      <header>
        <strong>Clinical Assistant</strong>
        <span>Answers from {patientName}’s recorded data · Local Ollama · Verify before acting</span>
        {messages.length > 0 && (
          <button type="button" className="btn secondary small" disabled={busy} onClick={() => setMessages([])}><Trash2 size={12} /> Clear chat</button>
        )}
      </header>
      <div className="patient-assistant-messages" aria-live="polite" ref={list}>
        {messages.length ? messages.map((item, index) => (
          <div className="assistant-message" key={`${index}-${item.question}`}>
            <b>You asked</b><p>{item.question}</p>
            {item.answer ? <><b>Assistant</b><p>{item.answer}</p></> : <p className="muted">Reading this patient’s record… the first answer can take a minute.</p>}
          </div>
        )) : <p className="assistant-placeholder">Ask a question about this patient, or pick a suggestion below.</p>}
      </div>
      <div className="patient-assistant-footer">
        <div className="assistant-suggestions">
          {suggestions.map((suggestion) => (
            <button type="button" key={suggestion} disabled={busy} onClick={() => ask(suggestion)}>{suggestion}</button>
          ))}
        </div>
        <form onSubmit={(event) => { event.preventDefault(); ask(question) }}>
          <input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask about this patient…" maxLength={1000} />
          {busy
            ? <button type="button" className="btn finalise-report-btn" onClick={() => abort.current?.abort()}><Square size={13} /> Stop</button>
            : <button className="btn finalise-report-btn" disabled={question.trim().length < 2}><Send size={15} /> Send</button>}
        </form>
      </div>
    </section>
  )
}
