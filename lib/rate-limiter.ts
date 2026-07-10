/**
 * Fila simples que limita a taxa de execução de tarefas assíncronas
 * (ex.: no máximo N requisições por segundo a uma API externa).
 */
export class RateLimiter {
  private queue: Array<() => void> = [];
  private running = false;
  private readonly intervalMs: number;

  constructor(maxPerSecond: number) {
    if (maxPerSecond <= 0) throw new Error("maxPerSecond deve ser maior que zero");
    this.intervalMs = 1000 / maxPerSecond;
  }

  schedule<T>(task: () => Promise<T>): Promise<T> {
    return new Promise<T>((resolve, reject) => {
      this.queue.push(() => {
        task().then(resolve, reject);
      });
      this.pump();
    });
  }

  private pump() {
    if (this.running) return;
    this.running = true;
    void this.drain();
  }

  private async drain() {
    while (this.queue.length > 0) {
      const next = this.queue.shift()!;
      next();
      await sleep(this.intervalMs);
    }
    this.running = false;
  }
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
