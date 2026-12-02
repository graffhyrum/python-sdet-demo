import type { ExtensionAPI, ExtensionCommandContext } from "@mariozechner/pi-coding-agent";
import { Type } from "typebox";
import { constants } from "node:fs";
import { access, mkdir, readFile, unlink, writeFile } from "node:fs/promises";
import { dirname, resolve, sep } from "node:path";

type ValidationMode = "fast" | "full";
type EditItem = { oldText: string; newText: string };
type ValidationStep = {
	name: string;
	status: string;
	duration_ms: number;
	command: string[];
	stdout?: string;
	stderr?: string;
	skipped_reason?: string | null;
};
type ValidationPayload = {
	ok: boolean;
	mode: ValidationMode;
	steps: ValidationStep[];
};

type GuardState = {
	enabled: boolean;
	lastValidation: ValidationPayload | null;
	lastMessage: string;
};

const state: GuardState = {
	enabled: true,
	lastValidation: null,
	lastMessage: "guard idle",
};

const PROTECTED_SEGMENTS = [
	`${sep}.git${sep}`,
	`${sep}.venv${sep}`,
	`${sep}node_modules${sep}`,
	`${sep}.pi${sep}`,
	".git",
	".venv",
	"node_modules",
	".pi",
];

const SOURCE_EXTENSIONS = new Set([".py", ".ts", ".tsx", ".js", ".json", ".yml", ".yaml", ".toml", ".md"]);
const FULL_VALIDATION_PATH_MARKERS = ["contracts", "sut", "harness", "gui", "tests", "scripts", ".github", "pyproject.toml", "docker-compose.yml"];

function isProtected(path: string): boolean {
	return PROTECTED_SEGMENTS.some((segment) => path.includes(segment));
}

function shouldAudit(path: string): boolean {
	return !isProtected(path);
}

function validationModeForPath(path: string): ValidationMode {
	if (FULL_VALIDATION_PATH_MARKERS.some((marker) => path.includes(marker))) {
		return "full";
	}
	const dot = path.lastIndexOf(".");
	const ext = dot >= 0 ? path.slice(dot) : "";
	return SOURCE_EXTENSIONS.has(ext) ? "full" : "fast";
}

async function exists(path: string): Promise<boolean> {
	try {
		await access(path, constants.F_OK);
		return true;
	} catch {
		return false;
	}
}

async function readText(path: string): Promise<string> {
	return await readFile(path, "utf-8");
}

async function writeText(path: string, content: string): Promise<void> {
	await mkdir(dirname(path), { recursive: true });
	await writeFile(path, content, "utf-8");
}

function applyEdits(original: string, edits: EditItem[]): string {
	const ranges = edits.map((edit) => {
		const start = original.indexOf(edit.oldText);
		if (start === -1) {
			throw new Error(`Could not find text to replace: ${JSON.stringify(edit.oldText)}`);
		}
		if (original.indexOf(edit.oldText, start + 1) !== -1) {
			throw new Error(`Replacement text is not unique: ${JSON.stringify(edit.oldText)}`);
		}
		return { start, end: start + edit.oldText.length, newText: edit.newText };
	});

	ranges.sort((a, b) => a.start - b.start);
	for (let i = 1; i < ranges.length; i++) {
		if (ranges[i].start < ranges[i - 1].end) {
			throw new Error("Edits overlap");
		}
	}

	let result = "";
	let cursor = 0;
	for (const range of ranges) {
		result += original.slice(cursor, range.start) + range.newText;
		cursor = range.end;
	}
	return result + original.slice(cursor);
}

function summarizeValidation(payload: ValidationPayload): string {
	const passed = payload.steps.filter((step) => step.status === "passed").length;
	const skipped = payload.steps.filter((step) => step.status === "skipped").length;
	const failed = payload.steps.filter((step) => step.status === "failed").length;
	return `${payload.mode} validation: ${payload.ok ? "pass" : "fail"} (${passed} passed, ${failed} failed, ${skipped} skipped)`;
}

async function runValidation(pi: ExtensionAPI, signal: AbortSignal, mode: ValidationMode): Promise<ValidationPayload> {
	const args = ["scripts/validate.py"];
	if (mode === "full") {
		args.push("--full");
	} else {
		args.push("--fast");
	}
	const result = await pi.exec("uv", ["run", "python", ...args], { signal, timeout: 180000 });
	const raw = result.stdout.trim() || result.stderr.trim();
	try {
		return JSON.parse(result.stdout) as ValidationPayload;
	} catch {
		return {
			ok: result.code === 0,
			mode,
			steps: [
				{
					name: "validator-output",
					status: result.code === 0 ? "passed" : "failed",
					duration_ms: 0,
					command: ["uv", "run", "python", "scripts/validate.py", mode === "full" ? "--full" : "--fast"],
					stdout: raw,
				},
			],
		};
	}
}

async function restorePath(path: string, existed: boolean, original: string): Promise<void> {
	if (existed) {
		await writeText(path, original);
	} else {
		await unlink(path).catch(() => undefined);
	}
}

async function captureLock(cwd: string): Promise<{ existed: boolean; original: string }> {
	const lockPath = resolve(cwd, "uv.lock");
	const existed = await exists(lockPath);
	return { existed, original: existed ? await readText(lockPath) : "" };
}

async function restoreLock(cwd: string, editedPath: string, snapshot: { existed: boolean; original: string }): Promise<void> {
	const lockPath = resolve(cwd, "uv.lock");
	if (resolve(editedPath) === lockPath) {
		return;
	}
	await restorePath(lockPath, snapshot.existed, snapshot.original);
}

async function validateMutation(
	pi: ExtensionAPI,
	ctx: ExtensionCommandContext,
	path: string,
	mode: ValidationMode,
	mutate: () => Promise<void>,
): Promise<{ ok: boolean; message: string; validation: ValidationPayload | null }> {
	const absolutePath = resolve(ctx.cwd, path);
	if (isProtected(absolutePath)) {
		return { ok: false, message: `Blocked protected path: ${path}`, validation: null };
	}

	const existed = await exists(absolutePath);
	const original = existed ? await readText(absolutePath) : "";
	let lock: { existed: boolean; original: string } | null = null;
	try {
		await mutate();
		lock = await captureLock(ctx.cwd);
		const validation = await runValidation(pi, ctx.signal, mode);
		state.lastValidation = validation;
		state.lastMessage = summarizeValidation(validation);
		if (!validation.ok) {
			await restorePath(absolutePath, existed, original);
			await restoreLock(ctx.cwd, absolutePath, lock);
			return { ok: false, message: `${path} reverted after ${state.lastMessage}`, validation };
		}
		return { ok: true, message: `${path} saved and ${state.lastMessage}`, validation };
	} catch (error) {
		await restorePath(absolutePath, existed, original);
		if (lock) {
			await restoreLock(ctx.cwd, absolutePath, lock);
		}
		return { ok: false, message: error instanceof Error ? error.message : String(error), validation: state.lastValidation };
	}
}

function renderStatus(): string {
	return state.enabled ? `validation guard: ${state.lastMessage}` : "validation guard: disabled";
}

export default function (pi: ExtensionAPI) {
	pi.on("session_start", async (_event, ctx) => {
		if (ctx.hasUI) {
			ctx.ui.setStatus("validation-guard", renderStatus());
		}
	});

	pi.on("tool_call", async (event, ctx) => {
		if (event.toolName !== "bash") {
			return undefined;
		}
		const command = String(event.input.command ?? "");
		if (/(\brm\s+(-rf?|--recursive)|\bsudo\b|\b(chmod|chown)\b.*777)/i.test(command)) {
			if (ctx.hasUI) {
				ctx.ui.notify(`Blocked dangerous bash command: ${command}`, "warning");
			}
			return { block: true, reason: "Dangerous command blocked by validation guard" };
		}
		return undefined;
	});

	pi.registerCommand("guard-status", {
		description: "Show validation guard status",
		handler: async (_args, ctx) => {
			if (ctx.hasUI) {
				ctx.ui.notify(renderStatus(), "info");
			}
		},
	});

	pi.registerCommand("guard-validate", {
		description: "Run project validation on demand",
		handler: async (args, ctx) => {
			const mode = String(args || "fast").toLowerCase() === "full" ? "full" : "fast";
			const payload = await runValidation(pi, ctx.signal, mode);
			state.lastValidation = payload;
			state.lastMessage = summarizeValidation(payload);
			if (ctx.hasUI) {
				ctx.ui.notify(state.lastMessage, payload.ok ? "success" : "error");
			}
		},
	});

	pi.registerTool({
		name: "project_validate",
		label: "Project Validate",
		description: "Run validation for the repository and return the normalized report.",
		parameters: Type.Object({
			mode: Type.Optional(Type.Union([Type.Literal("fast"), Type.Literal("full")])),
		}),
		async execute(_toolCallId, params, signal, _onUpdate, ctx) {
			const mode = params.mode === "full" ? "full" : "fast";
			const payload = await runValidation(pi, signal, mode);
			state.lastValidation = payload;
			state.lastMessage = summarizeValidation(payload);
			if (ctx.hasUI) {
				ctx.ui.setStatus("validation-guard", renderStatus());
			}
			return {
				content: [{ type: "text", text: state.lastMessage }],
				details: { validation: payload },
				isError: !payload.ok,
			};
		},
	});

	pi.registerTool({
		name: "write",
		label: "write (validated)",
		description: "Write a file and run validation. Failures are reverted automatically.",
		parameters: Type.Object({
			path: Type.String(),
			content: Type.String(),
		}),
		async execute(_toolCallId, params, signal, _onUpdate, ctx) {
			const path = String(params.path);
			const content = String(params.content);
			const mode = validationModeForPath(path);
			const result = await validateMutation(pi, ctx, path, mode, async () => writeText(resolve(ctx.cwd, path), content));
			if (ctx.hasUI) {
				ctx.ui.setStatus("validation-guard", renderStatus());
			}
			return {
				content: [{ type: "text", text: result.message }],
				details: { validation: result.validation },
				isError: !result.ok,
			};
		},
	});

	pi.registerTool({
		name: "edit",
		label: "edit (validated)",
		description: "Apply exact replacements and run validation. Failures are reverted automatically.",
		parameters: Type.Object({
			path: Type.String(),
			edits: Type.Array(
				Type.Object({
					oldText: Type.String(),
					newText: Type.String(),
				}),
			),
		}),
		async execute(_toolCallId, params, signal, _onUpdate, ctx) {
			const path = String(params.path);
			const edits = params.edits as EditItem[];
			const absolutePath = resolve(ctx.cwd, path);
			if (isProtected(absolutePath)) {
				return { content: [{ type: "text", text: `Blocked protected path: ${path}` }], details: {}, isError: true };
			}
			const existed = await exists(absolutePath);
			const original = existed ? await readText(absolutePath) : "";
			let lock: { existed: boolean; original: string } | null = null;
			try {
				const mutated = applyEdits(original, edits);
				await writeText(absolutePath, mutated);
				lock = await captureLock(ctx.cwd);
				const mode = validationModeForPath(path);
				const validation = await runValidation(pi, signal, mode);
				state.lastValidation = validation;
				state.lastMessage = summarizeValidation(validation);
				if (!validation.ok) {
					await restorePath(absolutePath, existed, original);
					await restoreLock(ctx.cwd, absolutePath, lock);
					return {
						content: [{ type: "text", text: `Edit reverted after ${state.lastMessage} for ${path}` }],
						details: { validation },
						isError: true,
					};
				}
				if (ctx.hasUI) {
					ctx.ui.setStatus("validation-guard", renderStatus());
				}
				return {
					content: [{ type: "text", text: `Edited ${path}; ${state.lastMessage}.` }],
					details: { validation },
				};
			} catch (error) {
				await restorePath(absolutePath, existed, original);
				if (lock) {
					await restoreLock(ctx.cwd, absolutePath, lock);
				}
				return {
					content: [{ type: "text", text: error instanceof Error ? error.message : String(error) }],
					details: { validation: state.lastValidation },
					isError: true,
				};
			}
		},
	});
}
