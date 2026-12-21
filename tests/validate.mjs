// 使用 Khronos 验证器检查交付模型，保留原始错误位置。
import {readFileSync} from 'node:fs';
import validator from 'gltf-validator';

const files=process.argv.slice(2);
if (!files.length) throw Error("需要 GLB 路径");
for (const path of files) {
  const {issues} = await validator.validateBytes(new Uint8Array(readFileSync(path)));
  console.log(path, issues.numErrors, "错误", issues.numWarnings, "警告");
  if (issues.numErrors || issues.numWarnings) {
    console.log(issues.messages.slice(0,10));
    process.exitCode=1;
  }
}
