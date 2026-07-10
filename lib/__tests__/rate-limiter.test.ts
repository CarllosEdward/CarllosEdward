import { describe, it, expect } from "vitest";
import { RateLimiter } from "../rate-limiter";

describe("RateLimiter", () => {
  it("executa todas as tarefas e resolve com o valor correto, na ordem", async () => {
    const limiter = new RateLimiter(50); // rápido para não deixar o teste lento
    const results = await Promise.all([1, 2, 3].map((n) => limiter.schedule(async () => n * 10)));
    expect(results).toEqual([10, 20, 30]);
  });

  it("respeita o intervalo mínimo entre execuções (rate limit)", async () => {
    const maxPerSecond = 10; // intervalo de 100ms
    const limiter = new RateLimiter(maxPerSecond);
    const timestamps: number[] = [];

    await Promise.all(
      [1, 2, 3].map(() =>
        limiter.schedule(async () => {
          timestamps.push(Date.now());
        })
      )
    );

    const gap1 = timestamps[1] - timestamps[0];
    const gap2 = timestamps[2] - timestamps[1];
    expect(gap1).toBeGreaterThanOrEqual(90); // tolerância de 10ms
    expect(gap2).toBeGreaterThanOrEqual(90);
  });

  it("propaga erros de uma tarefa sem interromper as demais", async () => {
    const limiter = new RateLimiter(100);
    const okPromise = limiter.schedule(async () => "ok");
    const failPromise = limiter.schedule(async () => {
      throw new Error("falhou");
    });

    await expect(failPromise).rejects.toThrow("falhou");
    await expect(okPromise).resolves.toBe("ok");
  });
});
