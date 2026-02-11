from autorag.parser import Parser
import multiprocessing
from autorag.chunker import Chunker
from autorag.data import sentence_splitter_modules, LazyInit
import warnings
import pandas as pd
import os
from pathlib import Path
import glob

warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")

def process_single_file(txt_file, output_dir):
    """处理单个txt文件"""
    try:
        # 读取txt文件
        with open(txt_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 获取相对路径作为文档ID
        doc_id = Path(txt_file).stem
        
        # 创建DataFrame
        df = pd.DataFrame({
            'texts': [content],
            'metadata': [{'source': txt_file}],
            'doc_id': [doc_id]
        })
        
        # 为每个文件创建单独的子目录
        file_dir = os.path.join(output_dir, doc_id)
        os.makedirs(file_dir, exist_ok=True)
        
        # 保存为parquet
        parsed_path = os.path.join(file_dir, "parsed_data.parquet")
        df.to_parquet(parsed_path)
        print(f"文件已解析: {txt_file} -> {parsed_path}")
        
        # 对该文件进行分块
        chunker = Chunker.from_parquet(
            parsed_data_path=parsed_path,
            project_dir=file_dir
        )
        print(f"开始分块处理: {doc_id}")
        chunker.start_chunking("Chunking_config.yaml")
        print(f"分块完成: {doc_id}")
        
        return True
        
    except Exception as e:
        print(f"处理文件 {txt_file} 时出错: {str(e)}")
        return False

def process_all_files(input_dir, output_dir="output_data"):
    """处理文件夹中的所有txt文件"""
    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)
    
    # 获取所有txt文件
    txt_files = glob.glob(os.path.join(input_dir, "**/*.txt"), recursive=True)
    
    if not txt_files:
        print("没有找到任何txt文件！")
        return
    
    # 处理每个文件
    success_count = 0
    fail_count = 0
    
    for txt_file in txt_files:
        print(f"\n处理文件: {txt_file}")
        if process_single_file(txt_file, output_dir):
            success_count += 1
        else:
            fail_count += 1
    
    print(f"\n处理完成！")
    print(f"成功处理: {success_count} 个文件")
    print(f"处理失败: {fail_count} 个文件")

if __name__ == '__main__':
    multiprocessing.freeze_support()
    
    # 设置输入和输出目录
    input_dir = "website"
    output_dir = "output_data"
    
    # 处理所有文件
    process_all_files(input_dir, output_dir)