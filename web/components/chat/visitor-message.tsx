export function VisitorMessage({ children }: { children: string }) {
  return (
    <p className="max-w-[85%] self-end rounded-lg bg-primary px-3 py-2 break-words whitespace-pre-wrap text-primary-foreground">
      {children}
    </p>
  );
}
