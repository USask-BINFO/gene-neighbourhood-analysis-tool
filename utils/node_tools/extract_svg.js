const fs = require("fs");
const puppeteer = require("puppeteer");
const path = require("path");

(async () => {
    const inputPath = process.argv[2];
    if (!inputPath) {
        console.error("Usage: node extract_svg.js <html_file_path>");
        process.exit(1);
    }

    const fullPath = path.resolve(inputPath);
    const browser = await puppeteer.launch({ headless: "new" });
    const page = await browser.newPage();

    // console.log("Opening file: ", `file://${fullPath}`);
    await page.goto(`file://${fullPath}`);

    // console.log("Waiting for function and svg.clusterMap to be defined");
    // Wait until SVG is present and gnat_serialize is defined
    await page.waitForFunction(() =>
        typeof window.gnat_serialise === "function" &&
        !!document.querySelector("svg.clusterMap")
    );

    // console.log("Next")
    const svgString = await page.evaluate(() => {
        const svg = document.querySelector("svg.clusterMap");
        const blob = window.gnat_serialise(d3.select(svg));
        return blob.text(); // Convert blob to string
    });

    const resolvedString = await svgString;
    const outputPath = path.join(path.dirname(fullPath), "." + path.basename(fullPath, ".html") + ".svg");
    // const outputPath = path.join(path.dirname(fullPath), ".representation.svg");
    fs.writeFileSync(outputPath, resolvedString);
    // console.log('SVG extracted and saved to', outputPath);

    await browser.close();
})();