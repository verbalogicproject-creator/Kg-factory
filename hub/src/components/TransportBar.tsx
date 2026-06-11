import React from 'react';
import { Play, Pause, SkipForward, Clock, Circle } from 'lucide-react';
import type { SAGEvent } from '../types/sag';

interface TransportBarProps {
  events: SAGEvent[];
  playheadIndex: number;
  isLiveMode: boolean;
  isPlaying: boolean;
  playbackSpeed: number;
  onPlayheadChange: (index: number | null) => void;
  onPlayingChange: (playing: boolean) => void;
  onSpeedChange: (speed: number) => void;
  onJumpToLive: () => void;
}

export const TransportBar: React.FC<TransportBarProps> = ({
  events,
  playheadIndex,
  isLiveMode,
  isPlaying,
  playbackSpeed,
  onPlayheadChange,
  onPlayingChange,
  onSpeedChange,
  onJumpToLive,
}) => {
  const handleScrub = (e: React.ChangeEvent<HTMLInputElement>) => {
    const idx = parseInt(e.target.value, 10);
    if (idx >= events.length - 1) {
      onJumpToLive();
    } else {
      onPlayheadChange(idx);
    }
  };

  const currentEvent = events[playheadIndex];
  const formattedTime = currentEvent
    ? new Date(currentEvent.timestamp).toLocaleTimeString()
    : 'No events';

  return (
    <div className="transport-bar">
      <div className="transport-controls">
        <button
          className={`transport-btn ${isPlaying ? 'active' : ''}`}
          onClick={() => onPlayingChange(!isPlaying)}
          disabled={events.length === 0}
          title={isPlaying ? 'Pause Replay' : 'Play Replay'}
        >
          {isPlaying ? <Pause size={18} /> : <Play size={18} />}
        </button>

        <button
          className={`transport-btn ${isLiveMode ? 'active-live' : ''}`}
          onClick={onJumpToLive}
          title="Jump to Live Edge"
        >
          <SkipForward size={18} />
          <span className="btn-text">Now</span>
        </button>
      </div>

      <div className="timeline-container">
        <div className="timeline-header">
          <span className="timeline-time">
            <Clock size={12} className="inline-icon" />{' '}
            {events.length > 0
              ? `Event ${playheadIndex + 1} of ${events.length} — ${formattedTime}`
              : formattedTime}
          </span>
          <div className="timeline-indicators">
            {isLiveMode ? (
              <span className="mode-badge live">
                <Circle size={8} fill="currentColor" className="pulse" />
                LIVE
              </span>
            ) : (
              <span className="mode-badge replay">REPLAY ({playheadIndex + 1}/{events.length})</span>
            )}
          </div>
        </div>

        <div className="timeline-scrubber-wrapper">
          <input
            type="range"
            min={0}
            max={Math.max(0, events.length - 1)}
            value={playheadIndex}
            onChange={handleScrub}
            className="timeline-range"
            disabled={events.length === 0}
          />
          <div className="timeline-ticks">
            {events.map((ev, idx) => (
              <div
                key={ev.id}
                className={`timeline-tick ${idx <= playheadIndex ? 'active' : ''}`}
                style={{
                  left: `${events.length > 1 ? (idx / (events.length - 1)) * 100 : 0}%`,
                }}
                title={`${ev.kind} (${new Date(ev.timestamp).toLocaleTimeString()})`}
              />
            ))}
          </div>
        </div>
      </div>

      <div className="transport-speed-selectors">
        {([0.5, 1, 2, 4] as const).map((speed) => (
          <button
            key={speed}
            className={`speed-btn ${playbackSpeed === speed ? 'active' : ''}`}
            onClick={() => onSpeedChange(speed)}
          >
            {speed}x
          </button>
        ))}
      </div>
    </div>
  );
};
