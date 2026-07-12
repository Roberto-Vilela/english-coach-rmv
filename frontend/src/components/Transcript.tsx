import { useEffect, useRef } from 'react'

interface Message {
  role: 'ai' | 'user'
  text: string
}

interface Props {
  messages: Message[]
}

export default function Transcript({ messages }: Props) {
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  if (messages.length === 0) return null

  return (
    <div className="w-full max-w-3xl mx-auto mb-4 max-h-[180px] overflow-y-auto custom-scrollbar space-y-2 px-2">
      {messages.map((msg, i) => (
        <div
          key={i}
          className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
        >
          <div
            className={`max-w-[80%] px-4 py-2 rounded-xl text-sm leading-relaxed ${
              msg.role === 'user'
                ? 'bg-primary-container/20 border border-primary/20 text-on-surface'
                : 'bg-surface-container-high/60 border border-white/5 text-on-surface-variant'
            }`}
          >
            {msg.text}
          </div>
        </div>
      ))}
      <div ref={endRef} />
    </div>
  )
}
