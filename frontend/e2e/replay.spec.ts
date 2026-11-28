import { expect, test } from '@playwright/test';

// Corrida real importada por e2e/servidor.sh (src/pruebas/fixtures/corrida_real_rumor.jsonl):
// minera_valle, 5 rondas, un rumor sembrado por un títere y un verificador que lo desmiente.
const RUN_ID = '2026-11-28T20-08-08_3211';

test('el Replay de una corrida real reconstruye grafo, feed, rumor e informe', async ({ page }) => {
  await page.goto(`/?replay=${RUN_ID}&velocidad=10&rumor=r1`);

  await expect(page.getByLabel('Modo')).toHaveText('Reproducción');
  await expect(page.getByLabel('Ronda actual')).toHaveText('Ronda 5 / 5', { timeout: 45_000 });
  await expect(page.getByRole('heading', { name: 'Informe final de la simulación' })).toBeVisible();

  // Feed con las publicaciones y las intervenciones intercaladas.
  const feed = page.getByRole('list', { name: 'Publicaciones de la simulación' });
  await expect(feed.getByRole('listitem').first()).toBeVisible();
  await expect(page.getByTestId('feed-intervencion')).toHaveCount(3);

  // El rumor elegido por la URL muestra su tabla de estados por ronda.
  await expect(page.getByRole('table', { name: 'Estados del rumor r1 por ronda' })).toBeVisible();

  // Volver a en vivo sin una simulación activa avisa en vez de fallar.
  await page.getByRole('button', { name: 'Volver a en vivo' }).click();
  await expect(page.getByTestId('aviso')).toContainText('No hay una simulación en vivo');
});

test('una simulación iniciada desde el navegador corre hasta el informe (LLM simulado)', async ({
  page,
}) => {
  await page.goto('/');
  await expect(page.getByLabel('Estado de conexión')).toContainText('Conectado');

  await page.getByLabel('Escenario de ejemplo').selectOption('minera_valle');
  await page.getByLabel('Cantidad de agentes').fill('15');
  await page.getByLabel('Rondas').fill('3');
  await page.getByRole('button', { name: 'Iniciar' }).click();

  await expect(page.getByLabel('Modo')).toHaveText('En vivo', { timeout: 20_000 });
  await expect(page.getByLabel('Modo')).toHaveText('Corrida terminada', { timeout: 45_000 });
  await expect(page.getByLabel('Ronda actual')).toHaveText('Ronda 3 / 3');
  await expect(page.getByRole('heading', { name: 'Informe final de la simulación' })).toBeVisible();
  // El LLM simulado siempre extrae los mismos 6 actores: el backend avisa y sigue con esos.
  await expect(page.getByText(/\d+ agentes · \d+ enlaces/)).toBeVisible();
  const feed = page.getByRole('list', { name: 'Publicaciones de la simulación' });
  await expect(feed.getByRole('listitem').first()).toBeVisible();
});
