// Run with Node.js built with Unicode 17 support. Node is only needed to regenerate data.
import { readFileSync, writeFileSync } from "node:fs";

if (process.versions.unicode !== "17.0") {
    throw new Error("Expected a Node.js build with Unicode 17.0 normalization data");
}

const hangulStart = 0xac00;
const hangulEnd = 0xd7a3;
const decompositions = new Map([[2, []], [3, []], [4, []]]);
const combiningMarks = [];

// These NFD-stable marks have the minimum and maximum nonzero combining classes.
const lowMark = "\u0334";
const highMark = "\u0345";
for (let codePoint = 0x80; codePoint <= 0x10ffff; codePoint++) {
    if (codePoint >= 0xd800 && codePoint <= 0xdfff) {
        continue;
    }
    const character = String.fromCodePoint(codePoint);
    const decomposition = character.normalize("NFD");
    if (decomposition !== character) {
        if (codePoint < hangulStart || codePoint > hangulEnd) {
            decompositions.get(Buffer.byteLength(character)).push([character, decomposition]);
        }
    } else if (
        (highMark + character).normalize("NFD") !== highMark + character ||
        (character + lowMark).normalize("NFD") !== character + lowMark
    ) {
        combiningMarks.push(character);
    }
}

function compareClasses(left, right) {
    if ((right + left).normalize("NFD") !== right + left) {
        return -1;
    }
    if ((left + right).normalize("NFD") !== left + right) {
        return 1;
    }
    return 0;
}

combiningMarks.sort(compareClasses);
let rank = 0;
let previous = "";
const ranks = combiningMarks.map((character) => {
    if (previous === "" || compareClasses(previous, character) !== 0) {
        rank++;
    }
    previous = character;
    return [character, rank];
});

function avocetString(text) {
    return JSON.stringify(text).replaceAll("{", "{{").replaceAll("}", "}}");
}

function table(name, entries) {
    for (const [key, value] of entries) {
        if (key.includes("\n") || String(value).includes("\n")) {
            throw new Error("A Unicode mapping contains the table delimiter");
        }
    }
    const rows = entries.map(([key, value]) => `${key}=${value}\n`).join("");
    return `const ${name}: str = ${avocetString("\n" + rows)}`;
}

function codePointRange(start, count) {
    return Array.from({ length: count }, (_, offset) => String.fromCodePoint(start + offset)).join("");
}

const generated = ["// Unicode 17.0 canonical decompositions and combining-class order."];
for (const [width, entries] of decompositions) {
    generated.push(table(`DECOMPOSITIONS_${width}`, entries));
}
generated.push(table("COMBINING_RANKS", ranks));
generated.push("");
generated.push(`const HANGUL_LEADS: str = ${avocetString(codePointRange(0x1100, 19))}`);
generated.push(`const HANGUL_VOWELS: str = ${avocetString(codePointRange(0x1161, 21))}`);
generated.push(`const HANGUL_TAILS: str = ${avocetString(codePointRange(0x11a8, 27))}`);
generated.push("");
generated.push("fn hangul_index(character: str) -> i64 {");
// Each initial consonant accounts for 21 vowels and 28 final-consonant states.
for (let block = 0; block < 19; block++) {
    const start = hangulStart + 588 * block;
    const syllables = codePointRange(start, 588);
    const last = String.fromCodePoint(start + 587);
    generated.push(`    if character <= ${avocetString(last)} {`);
    generated.push(`        let syllables = ${avocetString(syllables)}`);
    generated.push(`        return ${588 * block} + (syllables.find(character) ?? 0) / 3`);
    generated.push("    }");
}
generated.push("    return 0");
generated.push("}");

const path = new URL("./src/lib.avo", import.meta.url);
const source = readFileSync(path, "utf8");
const region = /(?<=\/\/ Generated Unicode tables begin\.\n)[\s\S]*(?=\/\/ Generated Unicode tables end\.)/;
if (!region.test(source)) {
    throw new Error("Unicode table markers are missing");
}
writeFileSync(path, source.replace(region, () => generated.join("\n") + "\n"));
