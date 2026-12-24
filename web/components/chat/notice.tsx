import { Alert, AlertDescription } from "@/components/ui/alert";

/** A message of the program about the chat itself: an error, a limit, a new conversation. */
export function Notice({ children, bad = false }: { children: string; bad?: boolean }) {
  return (
    <Alert variant={bad ? "destructive" : "default"}>
      <AlertDescription>{children}</AlertDescription>
    </Alert>
  );
}
