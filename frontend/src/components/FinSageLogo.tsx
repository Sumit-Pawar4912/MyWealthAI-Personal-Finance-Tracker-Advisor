import React from 'react'

interface LogoProps {
  size?: number
  showText?: boolean
  subtitle?: boolean
}

export const FinSageLogo: React.FC<LogoProps> = ({ size = 36, showText = true, subtitle = false }) => {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <svg
        width={size}
        height={size}
        viewBox="0 0 64 64"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="shrink-0"
      >
        <rect width="64" height="64" rx="16" fill="#0F172A" />
        <path
          d="M16 44L27 31L35 37L48 20"
          stroke="#3B82F6"
          strokeWidth="5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M40 20H48V28"
          stroke="#10B981"
          strokeWidth="5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="27" cy="31" r="3.5" fill="#60A5FA" />
        <circle cx="35" cy="37" r="3.5" fill="#10B981" />
      </svg>
      {showText && (
        <div className="leading-tight">
          <span className="text-xl font-bold tracking-tight text-slate-900 dark:text-white">
            FinSage <span className="text-primary-600 dark:text-primary-400">AI</span>
          </span>
          {subtitle && (
            <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
              Smarter Money. Better Decisions.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
