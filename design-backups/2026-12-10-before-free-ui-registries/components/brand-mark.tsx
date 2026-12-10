export function BergscopeMark({ className = "bergscope-mark" }: { className?: string }) {
  return <svg className={`bergscope-mark ${className}`} viewBox="0 0 40 40" fill="none" aria-hidden="true">
    <path d="M8 6.5h13.5c6.3 0 9.7 2.7 9.7 7.1 0 3.7-2.7 5.9-7.1 6.4 5.5.3 8.9 2.9 8.9 7.1 0 4.8-3.8 7.4-10.7 7.4H8V6.5Z" />
    <path d="M14 12.5v8h7.1c3.5 0 5.2-1.4 5.2-4s-1.9-4-5.6-4H14Zm0 13v3.8h8.2c3.5 0 5.3-.7 5.3-2.4 0-.9-.7-1.4-2.1-1.4H14Z" />
    <path d="M5 10v21" />
  </svg>;
}
