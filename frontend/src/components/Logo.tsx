type LogoProps = {
  size?: number
}

export function Logo({ size = 32 }: LogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
    >
      <rect width="32" height="32" rx="8" fill="currentColor" opacity="0.16" />
      <path
        d="M8 11.5h11.5a2 2 0 0 1 2 2V22"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
      />
      <rect
        x="7"
        y="8"
        width="13"
        height="11"
        rx="2"
        stroke="currentColor"
        strokeWidth="1.8"
      />
      <circle cx="22.5" cy="22.5" r="3.5" stroke="currentColor" strokeWidth="1.8" />
      <path
        d="M21.2 22.6l1 1.1 2.2-2.4"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}
