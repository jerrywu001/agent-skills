"""Coglogue · local Ming 0.5B / Lingguang. Only `install --yes` uses the network."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO = 'https://github.com/inclusionAI/Ming-3.0-tts.git'
REV = 'c88c023ea6ccc08fd1e7a1d289cb6246c21deff1'
MODEL = 'inclusionAI/Ming-3.0-tts-0.5b'
SNAPSHOT = 'ffd36ab5764c39c7e5565dfed66a3aeeced58ab9'
HOME = Path(os.environ.get('MING_TTS_HOME') or Path.home() / 'Ming-3.0-tts').expanduser().absolute()
WEIGHTS = HOME / 'models' / MODEL.split('/')[1]
VOICE = HOME / 'data/voice_presets/voice_audio/lingguang.wav'
PROMPT = '诶，你今天有空吗？我们能不能聊聊这件事啊？'
ENV = HOME / '.venv'
PY = ENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
CODE = HOME / 'modeling_bailingmm.py'
ORIGINAL = '61f80e8fb7b82c40f48165e1a667a2812af29c67c44ee4cb24a5e8fcea7c3b7f'
PATCHED = 'd30eb57c821ecc26c0bdfc1d67ae089cd2d5ecf80e8fd6ba2fae534e5a3754b1'
LARGE = {
    'model.safetensors': (2959055504, '45c4d78d8ad6b1d942e3da86ba035fece02de569f7b2ca7e9d121dfaf18d674c'),
    'campplus.onnx': (28303423, 'a6ac6a63997761ae2997373e2ee1c47040854b4b759ea41ec48e4e42df0f4d73'),
}
FILES = [*LARGE, 'config.json', 'tokenizer.json', 'tokenizer_config.json', 'vocab.json',
         'merges.txt', 'special_tokens_map.json', 'added_tokens.json']
OFFLINE = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')


def digest(file):
    h = hashlib.sha256()
    with file.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def source_id():
    return hashlib.sha256(CODE.read_bytes().replace(b'\r\n', b'\n')).hexdigest() if CODE.is_file() else None


def missing(verify=False):
    errors = []
    for name in FILES:
        path = WEIGHTS / name
        if not path.is_file() or not path.stat().st_size:
            errors.append('缺少 ' + name)
        elif name in LARGE:
            size, sha = LARGE[name]
            if path.stat().st_size != size or (verify and digest(path) != sha):
                errors.append('不完整或版本不符：' + name)
        elif name.endswith('.json'):
            try:
                json.loads(path.read_text(encoding='utf-8'))
            except ValueError:
                errors.append('无效 JSON：' + name)
    return errors


PROBE = '''
import sys, importlib.metadata as md
if sys.version_info[:2] != (3,12): raise RuntimeError('need Python 3.12')
for name, expected in [('torch','2.6.0'),('torchaudio','2.6.0'),('transformers','4.46.3')]:
    if md.version(name).split('+')[0]!=expected: raise RuntimeError(f'need {name}=={expected}')
import torch, torchaudio, onnxruntime, soundfile, accelerate, diffusers
sys.path.insert(0,sys.argv[1])
from infer import MingTTS, seed_everything
if soundfile.info(sys.argv[2]).frames < 1000: raise RuntimeError('invalid lingguang.wav')
'''


def check(verify=False):
    print('Ming 0.5B · Lingguang · CPU:', HOME, flush=True)
    problems = []
    for path in (HOME/'infer.py', HOME/'ming_tts.py', VOICE, PY):
        if not path.is_file():
            problems.append('缺少 ' + str(path.relative_to(HOME)))
    if source_id() != PATCHED:
        problems.append('未找到匹配的 CPU 兼容版 modeling_bailingmm.py')
    if not problems:
        result = subprocess.run([PY, '-I', '-B', '-c', PROBE, HOME, VOICE], cwd=HOME, env=OFFLINE,
                                capture_output=True, text=True)
        if result.returncode:
            problems.append('环境检查未通过：' + (result.stderr.strip() or str(result.returncode))[-520:])
    problems.extend(missing(verify))
    if problems:
        tools = [t for t in ('git', 'uv') if not shutil.which(t)]
        if tools:
            problems.append('安装前还需要：' + ', '.join(tools))
        raise ValueError('\n'.join(problems) + '\n请先确认安装位置和约 3 GB 权重下载。见 references/ming.md；确认后用 ming.py install --yes。')
    print('环境和模型文件检查通过' + ('（含权重 SHA-256）' if verify else '') + '；实际发声请用 sample。',flush=True)


def patch_cpu():
    if source_id() == PATCHED:
        return
    if source_id() != ORIGINAL or CODE.is_symlink():
        raise ValueError('上游文件版本不匹配或有本地修改，未打补丁。请使用独立空目录。')
    text = CODE.read_text(encoding='utf-8')
    text = text.replace('self.spk_head(se.to(self.device))', 'self.spk_head(se.to(self.device).to(self.spk_head.weight.dtype))')
    text = text.replace("torch.autocast(device_type='cuda',", 'torch.autocast(device_type=next(self.parameters()).device.type,')
    data = text.encode('utf-8')
    if hashlib.sha256(data).hexdigest() != PATCHED:
        raise ValueError('补丁检查失败，未写入。')
    backup = CODE.with_suffix('.py.orig')
    if not backup.exists():
        with backup.open('xb') as f:
            f.write(CODE.read_bytes())
    elif digest(backup) != digest(CODE):
        raise ValueError('已有不同的 .orig 备份，未覆盖。')
    CODE.write_bytes(data)


def install(args):
    if not args.yes:
        raise ValueError('未授权安装。先确认目录、依赖和下载量，再显式传 install --yes。')
    if not HOME.resolve().is_relative_to(Path.home().resolve()):
        raise ValueError('安装目录必须在当前用户主目录下。')
    if HOME.is_symlink() or ENV.is_symlink() or WEIGHTS.is_symlink() or HOME == Path.home():
        raise ValueError('请使用个人目录下独立的 Ming 安装目录，不要指向主目录本身或软链接。')
    if PY.is_file() and source_id() == PATCHED and not missing():
        return check(True)
    if not all(shutil.which(tool) for tool in ('uv', 'git')):
        raise ValueError('请先安装 Git 和 uv，见 references/ming.md。')
    if not HOME.exists() or not any(HOME.iterdir()):
        HOME.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=HOME.parent) as temp:
            dest = Path(temp) / 'repo'
            subprocess.run(['git', 'init', '-q', dest], check=True)
            subprocess.run(['git', 'remote', 'add', 'origin', REPO], cwd=dest, check=True)
            subprocess.run(['git', 'fetch', '--depth=1', 'origin', REV], cwd=dest, check=True)
            subprocess.run(['git', '-c', 'core.autocrlf=false', 'checkout', '--detach', REV], cwd=dest, check=True)
            if HOME.exists():
                HOME.rmdir()  # only succeeds for a still-empty directory
            dest.rename(HOME)
    if not (HOME/'.git').is_dir() or subprocess.check_output(['git','rev-parse','HEAD'], cwd=HOME, text=True).strip()!=REV:
        raise ValueError('已有目录不是指定版本，未覆盖。请设置 MING_TTS_HOME 指向新目录。')
    if subprocess.run(['git','diff','--quiet','HEAD','--','.',':(exclude)modeling_bailingmm.py'], cwd=HOME).returncode:
        raise ValueError('源码有其他修改，未覆盖。请使用新目录。')
    patch_cpu()
    if not PY.is_file():
        if ENV.exists():
            raise ValueError('发现残缺 .venv，请先备份并移开，不要整机复制旧虚拟环境。')
        subprocess.run(['uv','venv','--python','3.12',ENV], cwd=HOME, check=True)
    if not (ENV/'pyvenv.cfg').is_file():
        raise ValueError('不是独立虚拟环境。')
    subprocess.run([PY,'-I','-B','-c',
        "import sys; from pathlib import Path; sys.exit(0 if sys.version_info[:2]==(3,12) and Path(sys.prefix).resolve()==Path(sys.argv[1]).resolve() else '需要独立的 Python 3.12 虚拟环境。')", ENV], check=True)
    cmd = ['uv','pip','install','--python',PY,'-r','requirements.txt','huggingface-hub==0.36.2']
    if sys.platform != 'darwin':
        cmd.extend(['--torch-backend','cpu'])
    subprocess.run(cmd, cwd=HOME, check=True)
    if args.skip_weights:
        WEIGHTS.mkdir(parents=True,exist_ok=True)
        print('源码和环境已就位。模型请放入', WEIGHTS, '，再执行 check --verify。')
        return
    if missing():
        for name in FILES:
            file = WEIGHTS / name
            if file.is_symlink() or (file.exists() and name in LARGE and digest(file)!=LARGE[name][1]):
                raise ValueError(f'请先备份并移开异常文件：{file}')
        download = 'from huggingface_hub import snapshot_download; import sys; snapshot_download(sys.argv[1],revision=sys.argv[2],local_dir=sys.argv[3],allow_patterns=sys.argv[4:])'
        subprocess.run([PY,'-I','-B','-c',download,MODEL,SNAPSHOT,WEIGHTS,*FILES], cwd=HOME, check=True)
    check(True)


def record(args):
    check()
    if args.action=='sample':
        lines={'zh':[['你看，热量是怎么传出去的？']], 'en':[['How does the heat get out?']]}
    else:
        data=json.loads(args.input.read_text(encoding='utf-8'))
        if not isinstance(data,dict) or not isinstance(data.get('scripts',data),dict):
            raise ValueError('请提供分段的 lines.json 或 script.json')
        lines=data.get('scripts',data)
    jobs=[]
    for lang in (('zh','en') if args.lang=='both' else (args.lang,)):
        chapters=lines.get(lang)
        if not isinstance(chapters,list) or not chapters:
            raise ValueError(f'缺少 {lang} 段落数组')
        for i,parts in enumerate(chapters,1):
            if not isinstance(parts,list) or not parts or not all(isinstance(s,str) and s.strip() for s in parts):
                raise ValueError(f'{lang} 第 {i} 段应为非空句子数组')
            key=f'{lang}-part-{i:02}'
            take={'text':('' if lang=='zh' else ' ').join(parts),'lang':lang,'seed':args.seed,'voice':'lingguang','model':SNAPSHOT}
            wav=args.out/(key+'.wav'); meta=wav.with_suffix('.ming.json')
            if wav.exists() or meta.exists():
                if not (wav.is_file() and meta.is_file() and json.loads(meta.read_text(encoding='utf-8'))==dict(take,sha256=digest(wav))):
                    raise ValueError(f'原录音或稿件不匹配，不覆盖：{wav}。请另选 --out。')
                continue
            jobs.append((str(wav.absolute()),take))
    if not jobs:
        print('已复用全部同稿录音。');return
    args.out.mkdir(parents=True,exist_ok=True)
    payload=json.dumps([str(HOME),str(WEIGHTS),str(VOICE),PROMPT,jobs]).encode('utf-8')
    subprocess.run([PY,'-I','-B',Path(__file__).resolve(),'_speak'],input=payload,cwd=HOME,env=OFFLINE,check=True)


def speak():
    home,model_dir,voice,prompt,jobs=json.load(sys.stdin.buffer)
    sys.path.insert(0,home)
    from infer import MingTTS, seed_everything
    import soundfile as sf
    import numpy as np
    seed_everything(1895)
    model=MingTTS(model_dir,device='cpu',text_normalization=False)
    for name,take in jobs:
        path=Path(name); zh=take['lang']=='zh'; seed_everything(take['seed'])
        with tempfile.TemporaryDirectory(dir=path.parent) as d:
            tmp=Path(d)/'dry.wav'
            model.synthesize(task='TTS',text=take['text'],language_id='Chinese' if zh else 'English',
                prompt_wav_path=voice,prompt_text=prompt,use_spk_emb=True,max_length=34 if zh else 21,output_path=str(tmp))
            samples,sr=sf.read(tmp)
            if samples.ndim!=1 or len(samples)<sr*.15 or not np.isfinite(samples).all() or np.max(np.abs(samples))<.005:
                raise ValueError(f'无效音频：{path.name}')
            with path.open('xb') as f:
                f.write(tmp.read_bytes())
            with path.with_suffix('.ming.json').open('x',encoding='utf-8') as f:
                json.dump(dict(take,sha256=digest(path)),f,ensure_ascii=False,indent=2)
            print(f'{path}: {len(samples)/sr:.3f}s, {sr} Hz',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('check').add_argument('--verify',action='store_true',help='also hash the two model binaries')
    setup=sub.add_parser('install');setup.add_argument('--yes',action='store_true');setup.add_argument('--skip-weights',action='store_true')
    for name in ('sample','record'):
        p=sub.add_parser(name)
        if name=='record':p.add_argument('input',type=Path,help='lines.json or script.json')
        p.add_argument('--out',type=Path,required=True);p.add_argument('--lang',choices=('both','zh','en'),default='both');p.add_argument('--seed',type=int,default=1895)
    args=parser.parse_args()
    if args.action=='check':check(args.verify)
    elif args.action=='install':install(args)
    else:record(args)


if __name__=='__main__':
    try:
        if sys.argv[1:]==['_speak']:speak()
        else:main()
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        sys.exit(str(e))
