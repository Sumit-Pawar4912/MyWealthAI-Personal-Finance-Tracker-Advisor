import React, { useEffect, useRef, useState } from 'react'
import { Bot, Mic, MicOff, Send, Volume2, Square } from 'lucide-react'
import AppLayout from '../layout/AppLayout'
import apiClient from '../services/apiClient'

export const AssistantPage: React.FC = () => {
  const [messages, setMessages] = useState<any[]>([])
  const [suggestions, setSuggestions] = useState<string[]>([])
  const [conversationId, setConversationId] = useState<number | null>(null)
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)

  // Voice state
  const [recording, setRecording] = useState(false)
  const [voiceError, setVoiceError] = useState('')
  const [speakingId, setSpeakingId] = useState<string | null>(null)
  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const audioChunksRef = useRef<Blob[]>([])
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null)
  const endRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    const load = async () => {
      try {
        const [histRes, sugRes] = await Promise.all([
          apiClient.get('/api/v1/chat/history'),
          apiClient.get('/api/v1/chat/suggestions'),
        ])
        setSuggestions(sugRes.data.suggestions || [])
        setConversationId(histRes.data.active_conversation_id || null)
        if (histRes.data.messages?.length > 0) {
          setMessages(histRes.data.messages)
        } else {
          setMessages([
            {
              id: 'welcome',
              role: 'assistant',
              content:
                'Hello! I am FinSage AI, your RAG-powered financial assistant. Ask me about your spending, budgets, forecasts, subscriptions, or financial health score.',
            },
          ])
        }
      } catch (err) {
        console.error(err)
      }
    }
    load()
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const sendMessage = async (textToSend?: string) => {
    const msg = (textToSend ?? input).trim()
    if (!msg) return
    setInput('')
    const userMsg = { id: `u-${Date.now()}`, role: 'user', content: msg }
    setMessages((prev) => [...prev, userMsg])
    setLoading(true)
    try {
      const res = await apiClient.post('/api/v1/chat', {
        message: msg,
        conversation_id: conversationId,
      })
      if (res.data.conversation_id) setConversationId(res.data.conversation_id)
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${res.data.message_id || Date.now()}`,
          role: 'assistant',
          content: res.data.response,
        },
      ])
    } catch {
      setMessages((prev) => [
        ...prev,
        { id: `e-${Date.now()}`, role: 'assistant', content: 'Sorry, I could not process that request.' },
      ])
    } finally {
      setLoading(false)
    }
  }

  const toggleRecording = async () => {
    setVoiceError('')
    if (recording) {
      mediaRecorderRef.current?.stop()
      setRecording(false)
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream)
      audioChunksRef.current = []
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data)
      }
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop())
        const blob = new Blob(audioChunksRef.current, { type: 'audio/webm' })
        const fd = new FormData()
        fd.append('file', blob, 'voice.webm')
        try {
          const res = await apiClient.post('/api/v1/chat/voice/transcribe', fd, {
            headers: { 'Content-Type': 'multipart/form-data' },
          })
          if (res.data.transcript) {
            setInput(res.data.transcript)
          }
        } catch (err: any) {
          setVoiceError(err.response?.data?.detail || 'Voice transcription failed')
        }
      }
      mediaRecorderRef.current = recorder
      recorder.start()
      setRecording(true)
    } catch {
      setVoiceError('Microphone permission denied or unavailable.')
    }
  }

  const handleSpeak = async (id: string, text: string) => {
    if (speakingId === id) {
      audioPlayerRef.current?.pause()
      window.speechSynthesis?.cancel()
      setSpeakingId(null)
      return
    }
    setSpeakingId(id)
    try {
      const res = await apiClient.post('/api/v1/chat/voice/speak', { text }, { responseType: 'blob' })
      const url = URL.createObjectURL(res.data)
      const audio = new Audio(url)
      audioPlayerRef.current = audio
      audio.onended = () => setSpeakingId(null)
      await audio.play()
    } catch {
      if ('speechSynthesis' in window) {
        const utter = new SpeechSynthesisUtterance(text)
        utter.onend = () => setSpeakingId(null)
        window.speechSynthesis.speak(utter)
      } else {
        setSpeakingId(null)
      }
    }
  }

  return (
    <AppLayout>
      <div className="flex flex-col h-[calc(100vh-8.5rem)] fs-card p-0 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Bot className="w-5 h-5 text-primary-600" />
            <div>
              <h1 className="font-bold text-base">FinSage AI Financial Assistant</h1>
              <p className="text-xs text-slate-500">RAG-grounded in your verified transactions + Whisper Voice</p>
            </div>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.map((m) => (
            <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-primary-600 text-white'
                    : 'bg-slate-100 dark:bg-navy-800 text-slate-900 dark:text-slate-100'
                }`}
              >
                <p className="whitespace-pre-wrap">{m.content}</p>
                {m.role === 'assistant' && (
                  <button
                    onClick={() => handleSpeak(m.id, m.content)}
                    className="mt-2 inline-flex items-center gap-1 text-[11px] opacity-75 hover:opacity-100"
                  >
                    {speakingId === m.id ? <Square className="w-3 h-3" /> : <Volume2 className="w-3 h-3" />}
                    {speakingId === m.id ? 'Stop' : 'Listen'}
                  </button>
                )}
              </div>
            </div>
          ))}
          {loading && <p className="text-xs text-slate-400">FinSage AI is analyzing your records...</p>}
          <div ref={endRef} />
        </div>

        {/* Suggestions */}
        {suggestions.length > 0 && (
          <div className="px-5 py-2 border-t border-slate-100 dark:border-slate-800 flex gap-2 overflow-x-auto">
            {suggestions.slice(0, 5).map((s) => (
              <button
                key={s}
                onClick={() => setInput(s)}
                className="shrink-0 text-xs px-3 py-1.5 rounded-full bg-slate-100 dark:bg-navy-800 hover:bg-primary-50 dark:hover:bg-primary-950/40 text-slate-700 dark:text-slate-300 transition"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        {voiceError && (
          <div className="px-5 py-1.5 text-xs text-rose-600 bg-rose-50 dark:bg-rose-950/30">{voiceError}</div>
        )}

        {/* Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault()
            sendMessage()
          }}
          className="p-4 border-t border-slate-200 dark:border-slate-800 flex items-center gap-2"
        >
          <button
            type="button"
            onClick={toggleRecording}
            className={`p-2.5 rounded-xl border transition ${
              recording
                ? 'bg-rose-600 text-white border-rose-600'
                : 'border-slate-300 dark:border-slate-700 text-slate-600 dark:text-slate-300'
            }`}
            title={recording ? 'Stop recording' : 'Speak query (Whisper)'}
          >
            {recording ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
          </button>
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about your spending, budgets, or forecast..."
            className="fs-input"
          />
          <button type="submit" disabled={loading || !input.trim()} className="fs-btn-primary">
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </AppLayout>
  )
}

export default AssistantPage
