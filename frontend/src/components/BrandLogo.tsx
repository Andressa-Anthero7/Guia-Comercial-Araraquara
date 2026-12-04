interface BrandLogoProps {
  className?: string;
}

export function BrandLogo({ className = "" }: BrandLogoProps) {
  return (
    <span className={`relative inline-block ${className}`}>
      <img
        src="/assets/brand-logo.svg"
        alt="Guia Comercial Araraquara"
        width={555}
        height={230}
        className="block h-auto w-full max-w-full rounded bg-white object-contain"
      />
      <svg
        aria-hidden="true"
        viewBox="0 0 64 50"
        className="pointer-events-none absolute left-[73%] top-[-7%] w-[22%] rotate-[60deg] drop-shadow-sm"
      >
        <path d="M10 34C18 14 31 5 51 7c-2 9 0 17 6 23L10 34Z" fill="#d62828" stroke="#9f1717" strokeWidth="2" strokeLinejoin="round" />
        <path d="m7 32 49-5 3 9-50 6c-5 .6-8-7-2-10Z" fill="#fff" stroke="#dedede" strokeWidth="2" strokeLinejoin="round" />
        <circle cx="53" cy="8" r="7" fill="#fff" stroke="#dedede" strokeWidth="2" />
      </svg>
    </span>
  );
}
