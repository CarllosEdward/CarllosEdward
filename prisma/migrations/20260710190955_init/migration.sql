-- CreateTable
CREATE TABLE "User" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "email" TEXT NOT NULL,
    "passwordHash" TEXT NOT NULL,
    "name" TEXT,
    "createdAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- CreateTable
CREATE TABLE "Process" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "numeroCnj" TEXT NOT NULL,
    "numeroCnjFmt" TEXT NOT NULL,
    "cliente" TEXT NOT NULL,
    "parteContraria" TEXT,
    "tribunal" TEXT NOT NULL,
    "responsavel" TEXT,
    "tags" TEXT,
    "observacoes" TEXT,
    "lastSyncAt" DATETIME,
    "lastViewedAt" DATETIME,
    "createdAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" DATETIME NOT NULL
);

-- CreateTable
CREATE TABLE "Movement" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "processId" TEXT NOT NULL,
    "dataHora" DATETIME NOT NULL,
    "codigoTpu" TEXT,
    "descricao" TEXT NOT NULL,
    "categoria" TEXT NOT NULL,
    "isNew" BOOLEAN NOT NULL DEFAULT true,
    "syncedAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "Movement_processId_fkey" FOREIGN KEY ("processId") REFERENCES "Process" ("id") ON DELETE CASCADE ON UPDATE CASCADE
);

-- CreateTable
CREATE TABLE "SyncLog" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "processId" TEXT NOT NULL,
    "timestamp" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "status" TEXT NOT NULL,
    "mensagem" TEXT,
    "novosCount" INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT "SyncLog_processId_fkey" FOREIGN KEY ("processId") REFERENCES "Process" ("id") ON DELETE CASCADE ON UPDATE CASCADE
);

-- CreateIndex
CREATE UNIQUE INDEX "User_email_key" ON "User"("email");

-- CreateIndex
CREATE UNIQUE INDEX "Process_numeroCnj_key" ON "Process"("numeroCnj");

-- CreateIndex
CREATE INDEX "Process_tribunal_idx" ON "Process"("tribunal");

-- CreateIndex
CREATE INDEX "Process_responsavel_idx" ON "Process"("responsavel");

-- CreateIndex
CREATE INDEX "Movement_processId_idx" ON "Movement"("processId");

-- CreateIndex
CREATE UNIQUE INDEX "Movement_processId_dataHora_descricao_key" ON "Movement"("processId", "dataHora", "descricao");

-- CreateIndex
CREATE INDEX "SyncLog_processId_idx" ON "SyncLog"("processId");
