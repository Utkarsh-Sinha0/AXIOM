import React from 'react';

type AppErrorBoundaryProps = {
  children: React.ReactNode;
};

type AppErrorBoundaryState = {
  hasError: boolean;
  message?: string;
};

// Catch unexpected runtime errors so the UI doesn't hard-white-screen.
export class AppErrorBoundary extends React.Component<AppErrorBoundaryProps, AppErrorBoundaryState> {
  constructor(props: AppErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(error: unknown): AppErrorBoundaryState {
    const message = error instanceof Error ? error.message : String(error);
    return { hasError: true, message };
  }

  componentDidCatch(error: unknown) {
    // eslint-disable-next-line no-console
    console.error('App crashed:', error);
  }

  handleReload = () => {
    window.location.reload();
  };

  render() {
    if (!this.state.hasError) return this.props.children;

    return (
      <div className="absolute inset-0 flex items-center justify-center bg-background">
        <div className="surface-panel max-w-[520px] w-[92vw] p-6 text-center">
          <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">AXIOM Urban</div>
          <h1 className="mt-2 text-xl font-display font-semibold text-slate-900">Something went wrong</h1>
          <p className="mt-3 text-sm text-slate-600">
            The app hit a runtime error (often caused by the map renderer). Reloading should recover.
          </p>
          {this.state.message && (
            <div className="mt-4 rounded-2xl border border-white/40 bg-white/60 px-4 py-3 text-left text-xs font-mono text-slate-700">
              {this.state.message}
            </div>
          )}
          <button
            onClick={this.handleReload}
            className="mt-5 glass-button px-6 py-2 rounded-2xl font-semibold"
          >
            Reload
          </button>
        </div>
      </div>
    );
  }
}

