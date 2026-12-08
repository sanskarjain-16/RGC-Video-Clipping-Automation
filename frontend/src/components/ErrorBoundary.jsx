import { Component } from 'react';
import { Link } from 'react-router-dom';

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, errorMessage: '' };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      errorMessage: error?.message || 'An unexpected rendering error occurred.',
    };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-slate-950 p-6 text-slate-100">
          <div className="mx-auto max-w-2xl rounded-2xl border border-rose-500/30 bg-rose-500/10 p-6">
            <h2 className="text-lg font-semibold text-rose-300">
              Workspace Rendering Error
            </h2>
            <p className="mt-2 text-sm text-rose-200">{this.state.errorMessage}</p>
            <Link
              to="/"
              className="mt-4 inline-block rounded-lg bg-slate-800 px-4 py-2 text-xs font-medium text-white hover:bg-slate-700"
            >
              &larr; Back to Dashboard
            </Link>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
