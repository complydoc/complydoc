import { TooltipProvider } from "@/components/ui/tooltip";
import { Footer } from "@/sections/Footer";
import { GetStarted } from "@/sections/GetStarted";
import { Hero } from "@/sections/Hero";
import { Integrations } from "@/sections/Integrations";
import { Load } from "@/sections/Load";
import { Measured3 } from "@/sections/Measured3";
import { Trace } from "@/sections/Trace";
import { Nav } from "@/sections/Nav";

export function App() {
  return (
    <TooltipProvider>
      <Nav />
      <main>
        <Hero />
        <Load />
        <Measured3 />
        <Trace />
        <Integrations />
        <GetStarted />
      </main>
      <Footer />
    </TooltipProvider>
  );
}
