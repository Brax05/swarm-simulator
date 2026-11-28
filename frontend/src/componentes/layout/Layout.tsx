import { AreaGrafo } from './AreaGrafo';
import { BarraSuperior } from './BarraSuperior';
import { PanelConsola } from './PanelConsola';
import { PanelFeed } from './PanelFeed';

export function Layout() {
  return (
    <div className="flex min-h-screen flex-col bg-[var(--bg-pagina)] text-[var(--texto-principal)]">
      <BarraSuperior />

      <div className="mx-auto grid w-full max-w-[1600px] flex-1 grid-cols-1 gap-4 p-4 lg:grid-cols-[minmax(0,1fr)_360px]">
        <main className="flex min-w-0 flex-col">
          <AreaGrafo />
        </main>

        <PanelFeed />
      </div>

      <div className="mx-auto w-full max-w-[1600px] px-4 pb-4">
        <PanelConsola />
      </div>
    </div>
  );
}
