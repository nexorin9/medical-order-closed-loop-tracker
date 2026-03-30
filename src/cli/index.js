#!/usr/bin/env node

const { Command } = require('commander');
const path = require('path');
const fs = require('fs');
const { spawn } = require('child_process');

const projectRoot = path.resolve(__dirname, '..', '..');

function runPython(scriptPath, args = [], options = {}) {
    return new Promise((resolve, reject) => {
        const pythonCmd = process.platform === 'win32' ? 'python' : 'python3';
        const fullArgs = [scriptPath, ...args];
        const child = spawn(pythonCmd, fullArgs, {
            cwd: projectRoot,
            stdio: options.stdio || 'inherit',
            shell: true
        });

        if (options.stdio === 'pipe') {
            let stdout = '';
            let stderr = '';
            child.stdout.on('data', (data) => { stdout += data.toString(); });
            child.stderr.on('data', (data) => { stderr += data.toString(); });
            child.on('close', (code) => {
                if (code === 0) resolve(stdout);
                else reject(new Error(stderr || `Python script exited with code ${code}`));
            });
        } else {
            child.on('close', (code) => {
                if (code === 0) resolve();
                else reject(new Error(`Python script exited with code ${code}`));
            });
        }
    });
}

const program = new Command();

program
    .name('molc')
    .description('医嘱闭环断点地图 - 检测HIS医嘱全链路断点，生成断点地图和AI归因报告')
    .version('1.0.0');

// Global options
program.option('-i, --input <path>', '输入数据文件路径（JSON或SQLite）');
program.option('-o, --output <path>', '输出目录路径', 'outputs');
program.option('-f, --format <type>', '输出格式: json, html, markdown', 'html');
program.option('--config <path>', '配置文件路径');

// analyze command
program
    .command('analyze')
    .description('运行断点检测分析')
    .option('-i, --input <path>', '输入数据文件路径（JSON或SQLite）')
    .option('-o, --output <path>', '输出目录路径', 'outputs')
    .option('-t, --type <type>', '医嘱类型过滤: medication, lab, imaging, all', 'all')
    .option('--no-llm', '禁用LLM归因分析')
    .option('--timeout <hours>', '全局超时阈值（小时）', parseFloat)
    .action(async (options) => {
        try {
            const inputPath = options.input || program.opts().input;
            const outputPath = options.output || program.opts().output;

            if (!inputPath) {
                console.error('错误: 必须指定输入文件路径（--input）');
                process.exit(1);
            }

            const resolvedInput = path.resolve(inputPath);
            if (!fs.existsSync(resolvedInput)) {
                console.error(`错误: 输入文件不存在: ${resolvedInput}`);
                process.exit(1);
            }

            const resolvedOutput = path.resolve(outputPath);
            if (!fs.existsSync(resolvedOutput)) {
                fs.mkdirSync(resolvedOutput, { recursive: true });
            }

            console.log('开始断点检测分析...');
            console.log(`输入: ${resolvedInput}`);
            console.log(`输出: ${resolvedOutput}`);

            const args = [
                path.join(projectRoot, 'src', 'main.py'),
                '--input', resolvedInput,
                '--output', resolvedOutput
            ];

            if (options.noLlm) {
                args.push('--no-llm');
            }
            if (options.timeout) {
                args.push('--timeout', options.timeout.toString());
            }

            await runPython(args[0], args.slice(1));
            console.log('分析完成！');
        } catch (err) {
            console.error('分析失败:', err.message);
            process.exit(1);
        }
    });

// report command
program
    .command('report')
    .description('生成HTML可视化报告')
    .option('-i, --input <path>', '断点数据文件路径（JSON）')
    .option('-o, --output <path>', '输出HTML报告路径', 'outputs/report.html')
    .option('-d, --data <path>', 'Sankey数据文件路径', 'outputs/sankey_data.json')
    .action(async (options) => {
        try {
            const sankeyData = options.data || program.opts().data || path.join(projectRoot, 'outputs', 'sankey_data.json');
            const outputReport = options.output || path.join(projectRoot, 'outputs', 'report.html');

            const resolvedData = path.resolve(sankeyData);
            if (!fs.existsSync(resolvedData)) {
                console.error(`错误: Sankey数据文件不存在: ${resolvedData}`);
                console.error('请先运行 analyze 命令生成数据');
                process.exit(1);
            }

            console.log('生成HTML报告...');
            console.log(`数据: ${resolvedData}`);
            console.log(`输出: ${outputReport}`);

            const args = [
                path.join(projectRoot, 'src', 'visualization', 'report_generator.py'),
                '--sankey-data', resolvedData,
                '--output', outputReport
            ];

            await runPython(args[0], args.slice(1));
            console.log('报告生成完成！');
        } catch (err) {
            console.error('报告生成失败:', err.message);
            process.exit(1);
        }
    });

// config command
program
    .command('config')
    .description('查看或修改配置')
    .option('-s, --show', '显示当前配置')
    .option('-g, --get <key>', '获取指定配置项的值')
    .option('-S, --set <key> <value>', '设置指定配置项的值')
    .option('--reset', '重置为默认配置')
    .action(async (options) => {
        try {
            const configPath = path.join(projectRoot, 'config', 'default_config.yaml');
            const configExamplePath = path.join(projectRoot, 'config', 'default_config.yaml');

            if (!fs.existsSync(configPath)) {
                console.error('配置文件不存在，请先创建配置');
                console.log('使用 --set <key> <value> 设置配置项');
                process.exit(1);
            }

            if (options.show) {
                const content = fs.readFileSync(configPath, 'utf8');
                console.log(content);
            } else if (options.get) {
                // Simple key lookup
                const content = fs.readFileSync(configPath, 'utf8');
                const lines = content.split('\n');
                const key = options.get;
                const found = lines.find(line => line.trim().startsWith(key + ':'));
                if (found) {
                    console.log(found.trim());
                } else {
                    console.error(`配置项 '${key}' 不存在`);
                    process.exit(1);
                }
            } else if (options.set) {
                console.log(`设置配置项需要编辑 ${configPath}`);
                console.log('建议直接编辑配置文件');
            } else if (options.reset) {
                console.log('重置配置需要编辑默认配置文件');
            } else {
                // Default: show help
                program.commands.find(c => c.name() === 'config').help();
            }
        } catch (err) {
            console.error('配置操作失败:', err.message);
            process.exit(1);
        }
    });

// serve command
program
    .command('serve')
    .description('启动本地HTTP服务查看报告')
    .option('-p, --port <port>', '端口号', '8080')
    .option('-o, --output <path>', '报告目录', 'outputs')
    .action(async (options) => {
        try {
            const http = require('http');
            const url = require('url');
            const outputDir = path.resolve(options.output);

            if (!fs.existsSync(outputDir)) {
                console.error(`错误: 报告目录不存在: ${outputDir}`);
                console.error('请先运行 analyze 和 report 命令');
                process.exit(1);
            }

            const reportPath = path.join(outputDir, 'report.html');
            if (!fs.existsSync(reportPath)) {
                console.error(`错误: 报告文件不存在: ${reportPath}`);
                process.exit(1);
            }

            const server = http.createServer((req, res) => {
                const parsedUrl = url.parse(req.url, true);
                let filePath = parsedUrl.pathname === '/' ? '/report.html' : parsedUrl.pathname;
                filePath = path.join(outputDir, filePath);

                const ext = path.extname(filePath);
                const contentTypes = {
                    '.html': 'text/html',
                    '.json': 'application/json',
                    '.js': 'application/javascript',
                    '.css': 'text/css',
                    '.png': 'image/png',
                    '.jpg': 'image/jpeg',
                };
                const contentType = contentTypes[ext] || 'text/plain';

                fs.readFile(filePath, (err, content) => {
                    if (err) {
                        if (err.code === 'ENOENT') {
                            res.writeHead(404);
                            res.end('404 Not Found');
                        } else {
                            res.writeHead(500);
                            res.end('Server Error');
                        }
                    } else {
                        res.writeHead(200, { 'Content-Type': contentType });
                        res.end(content);
                    }
                });
            });

            server.listen(options.port, () => {
                console.log(`医嘱闭环断点地图报告服务已启动`);
                console.log(`访问地址: http://localhost:${options.port}`);
                console.log(`按 Ctrl+C 停止服务`);
            });
        } catch (err) {
            console.error('服务启动失败:', err.message);
            process.exit(1);
        }
    });

program.parse(process.argv);

if (!process.argv.slice(2).length) {
    program.help();
}
