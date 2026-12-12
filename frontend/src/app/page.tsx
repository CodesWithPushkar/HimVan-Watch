import { Suspense } from 'react';
import CommandShell from '@/components/CommandShell';

export default function HomePage() {
  return (
    <Suspense fallback={<div className="h-[100dvh] w-full bg-[#040d0a]" />}>
      <CommandShell />
    </Suspense>
  );
}
