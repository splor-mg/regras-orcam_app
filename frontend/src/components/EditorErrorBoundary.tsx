import { Component, type ReactNode } from 'react'

type EditorErrorBoundaryProps = {
  children: ReactNode
  fallback: ReactNode
}

type EditorErrorBoundaryState = {
  error: Error | null
}

export class EditorErrorBoundary extends Component<
  EditorErrorBoundaryProps,
  EditorErrorBoundaryState
> {
  state: EditorErrorBoundaryState = { error: null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  componentDidCatch(error: Error) {
    console.error('Falha ao desenhar o JDM', error)
  }

  render() {
    if (this.state.error) {
      return (
        <>
          {this.props.fallback}
          <p className="page-status page-status-error">{this.state.error.message}</p>
        </>
      )
    }
    return this.props.children
  }
}
