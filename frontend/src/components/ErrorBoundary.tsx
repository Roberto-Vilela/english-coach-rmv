import { Component, type ReactNode } from 'react'

interface Props {
  children: ReactNode
}

interface State {
  hasError: boolean
  message: string
}

export default class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, message: '' }

  static getDerivedStateFromError(error: unknown): State {
    return { hasError: true, message: error instanceof Error ? error.message : String(error) }
  }

  componentDidCatch(error: unknown): void {
    console.error('UI error:', error)
  }

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <div className="flex items-center justify-center min-h-screen p-8">
          <div className="max-w-md text-center">
            <p className="text-lg font-bold text-on-surface">Something went wrong</p>
            <p className="text-sm text-on-surface-variant mt-2">{this.state.message}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-4 font-semibold text-primary hover:underline"
            >
              Reload the app
            </button>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}
