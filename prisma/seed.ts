import { prisma } from "../lib/prisma";
import { validateCnj } from "../lib/cnj";
import { classifyMovement } from "../lib/classification";
import bcrypt from "bcryptjs";

const SAMPLE_PROCESSES = [
  {
    numeroProcesso: "1048291-26.2024.8.26.0114",
    cliente: "Carlos Eduardo A. Cordeiro",
    parteContraria: "FGR Urbanismo Belém",
    tribunal: "TJSP",
    responsavel: "Dr. Mateus Fachin",
    tags: "imobiliário; repetitivo-1420",
    observacoes: "REsp suspenso — Tema 1420 STJ",
    movimentos: [
      { diasAtras: 30, codigoTpu: "26", descricao: "Distribuição por sorteio" },
      { diasAtras: 20, codigoTpu: "60", descricao: "Expedição de carta de citação" },
      { diasAtras: 2, codigoTpu: "193", descricao: "Intimação da parte autora sobre pauta de audiência" },
    ],
  },
  {
    numeroProcesso: "0001234-08.2023.8.26.0100",
    cliente: "Ana Beatriz Souza",
    parteContraria: "Banco Nacional S.A.",
    tribunal: "TJSP",
    responsavel: "Dra. Larissa Prado",
    tags: "bancário",
    observacoes: null,
    movimentos: [
      { diasAtras: 90, codigoTpu: "26", descricao: "Distribuição por dependência" },
      { diasAtras: 15, codigoTpu: "11009", descricao: "Decisão que defere tutela de urgência" },
      { diasAtras: 1, codigoTpu: "219", descricao: "Publicada sentença de procedência parcial" },
    ],
  },
  {
    numeroProcesso: "0009999-03.2022.8.19.0001",
    cliente: "Construtora Horizonte Ltda.",
    parteContraria: "Município do Rio de Janeiro",
    tribunal: "TJRJ",
    responsavel: "Dr. Mateus Fachin",
    tags: "administrativo; licitação",
    observacoes: "Aguardando julgamento de agravo",
    movimentos: [
      { diasAtras: 200, codigoTpu: "26", descricao: "Distribuição por sorteio" },
      { diasAtras: 60, codigoTpu: "11010", descricao: "Despacho saneador" },
      { diasAtras: 10, codigoTpu: "466", descricao: "Interposto agravo de instrumento pela parte contrária" },
    ],
  },
];

async function main() {
  for (const p of SAMPLE_PROCESSES) {
    const cnj = validateCnj(p.numeroProcesso);
    if (!cnj.valid) {
      throw new Error(`Número CNJ inválido no seed: ${p.numeroProcesso} — ${cnj.error}`);
    }

    const proc = await prisma.process.upsert({
      where: { numeroCnj: cnj.digits },
      update: {},
      create: {
        numeroCnj: cnj.digits,
        numeroCnjFmt: cnj.formatted,
        cliente: p.cliente,
        parteContraria: p.parteContraria,
        tribunal: p.tribunal,
        responsavel: p.responsavel,
        tags: p.tags,
        observacoes: p.observacoes,
        lastSyncAt: new Date(),
      },
    });

    for (const m of p.movimentos) {
      const dataHora = new Date(Date.now() - m.diasAtras * 24 * 60 * 60 * 1000);
      await prisma.movement.upsert({
        where: {
          processId_dataHora_descricao: {
            processId: proc.id,
            dataHora,
            descricao: m.descricao,
          },
        },
        update: {},
        create: {
          processId: proc.id,
          dataHora,
          codigoTpu: m.codigoTpu,
          descricao: m.descricao,
          categoria: classifyMovement(m.codigoTpu, m.descricao),
          isNew: m.diasAtras <= 7,
        },
      });
    }

    await prisma.syncLog.create({
      data: {
        processId: proc.id,
        status: "success",
        mensagem: "Sincronização inicial (seed)",
        novosCount: p.movimentos.filter((m) => m.diasAtras <= 7).length,
      },
    });
  }

  const email = "advogado@escritorio.com.br";
  const existingUser = await prisma.user.findUnique({ where: { email } });
  if (!existingUser) {
    await prisma.user.create({
      data: {
        email,
        passwordHash: await bcrypt.hash("mudeesta123", 10),
        name: "Advogado Responsável",
      },
    });
    console.log(`Usuário de exemplo criado: ${email} / senha: mudeesta123 (troque após o primeiro acesso)`);
  }

  console.log(`Seed concluído: ${SAMPLE_PROCESSES.length} processos de exemplo.`);
}

main()
  .catch((err) => {
    console.error(err);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
