import type { Metadata } from 'next';
import ErrorBoundary from '@/components/ErrorBoundary';
import './globals.css';

export const metadata: Metadata = {
  title: 'HimVan Watch — Uttarakhand Forest Health & Fire Intelligence',
  description: 'Autonomous satellite, GIS, weather, and field-verification platform for Uttarakhand forests.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#04060c] text-slate-100 antialiased">
        <ErrorBoundary name="HimVan Watch">{children}</ErrorBoundary>
      </body>
    </html>
  );
}
