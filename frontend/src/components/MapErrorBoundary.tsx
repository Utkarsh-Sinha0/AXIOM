import React from 'react';

interface MapErrorBoundaryState {
  hasError: boolean;
  errorMessage: string | null;
}

export class MapErrorBoundary extends React.Component<React.PropsWithChildren, MapErrorBoundaryState> {
  constructor(props: React.PropsWithChildren) {
    super(props);
    this.state = { hasError: false, errorMessage: null };
  }

  static getDerivedStateFromError(error: Error): MapErrorBoundaryState {
    return { hasError: true, errorMessage: error.message };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    // Log for debugging; keep UI alive.
    console.error('MapErrorBoundary caught error:', error, info);
  }

  handleReload = () => {
    window.location.reload();
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="absolute inset-0 z-30 flex items-center justify-center bg-white/60 backdrop-blur-sm">
          <div className="surface-panel max-w-md px-6 py-5 text-center">
            <div className="text-sm font-semibold text-slate-800">Map renderer paused</div>
            <p className="mt-2 text-xs text-slate-500">
              The map crashed while updating. Reload to recover.
            </p>
            {this.state.errorMessage && (
              <div className="mt-2 text-[11px] text-slate-400">
                {this.state.errorMessage}
              </div>
            )}
            <button
              onClick={this.handleReload}
              className="mt-4 glass-button px-4 py-2 text-xs"
            >
              Reload dashboard
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
