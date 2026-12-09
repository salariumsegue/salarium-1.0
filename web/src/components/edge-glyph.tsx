import Image from "next/image";

// The bust is decorative next to the word "Salarium", so it carries an empty
// alt text. Screen readers and text-only readers hear the name once.
export function SalariumMark({ size = 36, className = "" }: { size?: number; className?: string }) {
  return <Image src="/salarium-roman-bust.png" alt="" width={size} height={size} className={className} priority />;
}

export function SalariumLogo({ className = "" }: { className?: string }) {
  return (
    <span className={`salarium-logo ${className}`}>
      <SalariumMark />
      <span className="salarium-wordmark">Salarium</span>
    </span>
  );
}
