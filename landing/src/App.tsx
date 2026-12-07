import { TooltipProvider } from "@/components/ui/tooltip";
import { Footer } from "@/sections/Footer";
import { GetStarted } from "@/sections/GetStarted";
import { Hero } from "@/sections/Hero";
import { Integrations } from "@/sections/Integrations";
import { HardDocs } from "@/sections/HardDocs";
import { Measured3 } from "@/sections/Measured3";
import { Trace } from "@/sections/Trace";
import { Nav } from "@/sections/Nav";

export function App() {
  return (
    <TooltipProvider>
      <Nav />
      <main>
        <Hero />
        <Trace />
        <Measured3 />
        <HardDocs />
        <Integrations />
        <GetStarted />
      </main>
      <Footer />
    </TooltipProvider>
  );
}
