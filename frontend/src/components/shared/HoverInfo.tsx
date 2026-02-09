import React from 'react';
import { createPortal } from 'react-dom';

interface HoverInfoProps {
  title: string;
  status?: string;
  description?: string;
  example?: string;
  details?: string[];
  widthClassName?: string;
  positionClassName?: string;
  children: React.ReactNode;
}

export const HoverInfo: React.FC<HoverInfoProps> = ({
  title,
  status,
  description,
  example,
  details,
  widthClassName,
  positionClassName,
  children,
}) => {
  const anchorRef = React.useRef<HTMLDivElement | null>(null);
  const hideTimeoutRef = React.useRef<number | null>(null);
  const [visible, setVisible] = React.useState(false);
  const [style, setStyle] = React.useState<React.CSSProperties | null>(null);

  const computePlacement = React.useCallback(() => {
    const anchor = anchorRef.current;
    if (!anchor) return;
    const rect = anchor.getBoundingClientRect();
    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;
    const placementHint = positionClassName || 'top-full left-0';
    const preferTop = placementHint.includes('top-') && !placementHint.includes('top-full');
    const preferRight = placementHint.includes('right');
    const preferLeft = placementHint.includes('left');

    const width = 288;
    const height = 220;
    let top = rect.bottom + 10;
    if (preferTop || rect.bottom + height > viewportHeight - 12) {
      top = rect.top - height - 10;
    }

    let left = rect.left;
    if (preferRight) {
      left = rect.right - width;
    } else if (!preferLeft) {
      left = rect.left + rect.width / 2 - width / 2;
    }

    left = Math.max(12, Math.min(left, viewportWidth - width - 12));
    top = Math.max(12, Math.min(top, viewportHeight - height - 12));

    setStyle({ position: 'fixed', top, left, width, zIndex: 2147483647, pointerEvents: 'auto' });
  }, [positionClassName]);

  React.useEffect(() => {
    if (!visible) return;
    computePlacement();
    const handleResize = () => computePlacement();
    window.addEventListener('scroll', handleResize, true);
    window.addEventListener('resize', handleResize);
    return () => {
      window.removeEventListener('scroll', handleResize, true);
      window.removeEventListener('resize', handleResize);
    };
  }, [visible, computePlacement]);

  const showTooltip = () => {
    if (hideTimeoutRef.current) {
      window.clearTimeout(hideTimeoutRef.current);
      hideTimeoutRef.current = null;
    }
    setVisible(true);
  };

  const scheduleHide = () => {
    if (hideTimeoutRef.current) {
      window.clearTimeout(hideTimeoutRef.current);
    }
    hideTimeoutRef.current = window.setTimeout(() => {
      setVisible(false);
    }, 120);
  };

  React.useEffect(() => {
    return () => {
      if (hideTimeoutRef.current) {
        window.clearTimeout(hideTimeoutRef.current);
      }
    };
  }, []);

  return (
    <div
      ref={anchorRef}
      className="relative inline-flex"
      onMouseEnter={showTooltip}
      onMouseLeave={scheduleHide}
      onFocus={showTooltip}
      onBlur={scheduleHide}
    >
      {children}
      {visible && style && createPortal(
        <div
          style={style}
          onMouseEnter={showTooltip}
          onMouseLeave={scheduleHide}
          className={`${widthClassName || 'w-72'} max-h-64 overflow-y-auto rounded-2xl border border-white/90 bg-white/95 p-4 shadow-[0_32px_84px_rgba(15,23,42,0.32)] backdrop-blur-2xl`}
        >
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono">Info</div>
          <div className="text-sm font-semibold text-slate-800 mt-1">{title}</div>
          {status && (
            <div className="text-xs text-primary font-semibold mt-1">{status}</div>
          )}
          {description && (
            <div className="text-xs text-slate-700 mt-2">{description}</div>
          )}
          {example && (
            <div className="text-[11px] text-slate-600 mt-2">
              <span className="font-semibold text-slate-700">Example:</span> {example}
            </div>
          )}
          {details && details.length > 0 && (
            <ul className="text-[11px] text-slate-600 mt-2 space-y-1 list-disc list-inside">
              {details.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          )}
        </div>,
        document.body
      )}
    </div>
  );
};
