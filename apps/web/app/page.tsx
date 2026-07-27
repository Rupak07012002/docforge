import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

async function getHello() {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  try {
    const res = await fetch(`${apiUrl}/api/hello`, { cache: "no-store" });
    if (!res.ok) return null;
    return (await res.json()) as { message: string };
  } catch {
    return null;
  }
}

export default async function Home() {
  const hello = await getHello();

  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 p-24">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle>docforge</CardTitle>
          <CardDescription>
            Next.js 15 + Tailwind + shadcn/ui, talking to a FastAPI service traced with Langfuse.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <p className="text-sm">
            API says:{" "}
            <span className="font-mono">
              {hello ? hello.message : "(services/api is not running)"}
            </span>
          </p>
          <Button asChild>
            <a href="http://localhost:8000/docs" target="_blank" rel="noreferrer">
              Open API docs
            </a>
          </Button>
        </CardContent>
      </Card>
    </main>
  );
}
