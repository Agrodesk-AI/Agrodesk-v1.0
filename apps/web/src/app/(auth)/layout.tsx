import { Appearance } from "@/components/appearance";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-md flex-col justify-center px-6">
      <div className="mb-4 flex justify-end"><Appearance /></div>
      {children}
    </main>
  );
}
