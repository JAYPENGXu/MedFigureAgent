const [major] = process.versions.node.split(".").map(Number);

if (major < 20) {
  console.error(
    [
      "",
      `MedFigure Agent requires Node.js 20+, but found ${process.version}.`,
      "Run `nvm install 20 && nvm use 20`, then reinstall dependencies with `npm ci`.",
      "",
    ].join("\n"),
  );
  process.exit(1);
}
