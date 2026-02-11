import chromadb
from chromadb.config import Settings
import pandas as pd
from chromadb.utils import embedding_functions
import os
import glob
from datetime import datetime
from collections import defaultdict
import hashlib
import chromadb.utils.embedding_functions as embedding_functions

def process_metadata(metadata):
    """处理元数据，将复杂类型转换为简单类型"""
    if isinstance(metadata, dict):
        processed_metadata = {}
        for key, value in metadata.items():
            # 处理datetime对象
            if isinstance(value, datetime):
                processed_metadata[key] = value.isoformat()
            # 处理None值
            elif value is None:
                processed_metadata[key] = "none"
            # 处理其他基本类型
            elif isinstance(value, (str, int, float, bool)):
                processed_metadata[key] = value
            else:
                processed_metadata[key] = str(value)
        return processed_metadata
    return {"source": str(metadata)}

def get_content_hash(content):
    """计算内容的哈希值"""
    return hashlib.md5(content.encode()).hexdigest()

def remove_duplicates(documents, ids, metadatas):
    """去除重复内容"""
    unique_docs = {}  # 使用哈希值作为键来存储唯一文档
    duplicate_count = 0
    
    for doc, doc_id, metadata in zip(documents, ids, metadatas):
        doc_hash = get_content_hash(doc)
        if doc_hash not in unique_docs:
            unique_docs[doc_hash] = (doc, doc_id, metadata)
        else:
            duplicate_count += 1
    
    # 转换回列表
    unique_documents = []
    unique_ids = []
    unique_metadatas = []
    
    for doc, doc_id, metadata in unique_docs.values():
        unique_documents.append(doc)
        unique_ids.append(doc_id)
        unique_metadatas.append(metadata)
    
    print(f"发现并移除了 {duplicate_count} 个重复文档")
    return unique_documents, unique_ids, unique_metadatas

def create_chroma_db(output_data_dir="output_data"):
    try:
        # 从环境变量获取 API Key
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("请设置环境变量 OPENAI_API_KEY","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")
            
        # 1. 创建持久化存储目录
        if not os.path.exists("db"):
            os.makedirs("db")
        
        # 2. 创建客户端
        client = chromadb.PersistentClient(path="db")

        # 3. 创建 OpenAI embedding 函数
        openai_ef = embedding_functions.OpenAIEmbeddingFunction(
            api_key=api_key,  # 使用环境变量中的 API Key
            model_name="text-embedding-3-small"
        )
        
        # 4. 设置余弦相似度作为度量方式
        print("创建集合")
        collection = client.create_collection(
            name="raw_data_collection",
            metadata={"hnsw:space": "cosine"},
            embedding_function=openai_ef
        )

        # 4. 读取所有分块文件
        all_documents = []
        all_ids = []
        all_metadatas = []
        
        # 获取所有文件夹中的0.parquet文件
        chunk_files = glob.glob(os.path.join(output_data_dir, "*", "0.parquet"))
        print(f"找到 {len(chunk_files)} 个分块文件")
        
        # 收集所有数据
        for chunk_file in chunk_files:
            try:
                df = pd.read_parquet(chunk_file)
                folder_name = os.path.basename(os.path.dirname(chunk_file))
                
                for idx, row in df.iterrows():
                    try:
                        doc_id = f"{folder_name}_chunk_{idx}"
                        metadata = process_metadata({
                            "source": folder_name,
                            "chunk_id": idx,
                            "file_path": chunk_file
                        })
                        
                        all_documents.append(row['contents'])
                        all_ids.append(doc_id)
                        all_metadatas.append(metadata)
                        
                    except Exception as e:
                        print(f"处理分块 {idx} 时出错: {str(e)}")
                        continue
                
                print(f"成功处理文件: {chunk_file}")
                    
            except Exception as e:
                print(f"处理文件 {chunk_file} 时出错: {str(e)}")
                continue
        
        # 5. 去重处理
        print("\n开始去重处理...")
        unique_documents, unique_ids, unique_metadatas = remove_duplicates(
            all_documents, all_ids, all_metadatas
        )
        
        # 6. 添加去重后的数据到collection
        if unique_documents:
            batch_size = 1000
            print(f"开始添加 {len(unique_documents)} 条去重后的数据")
            
            for i in range(0, len(unique_documents), batch_size):
                end_idx = min(i + batch_size, len(unique_documents))
                collection.add(
                    documents=unique_documents[i:end_idx],
                    ids=unique_ids[i:end_idx],
                    metadatas=unique_metadatas[i:end_idx]
                )
                print(f"成功添加第 {i+1} 到 {end_idx} 条数据")
            
            print(f"总共成功添加 {len(unique_documents)} 个唯一文档块到数据库")
        else:
            print("没有找到任何文档块")
        
        return collection
    
    except Exception as e:
        print(f"创建数据库时发生错误: {str(e)}")
        return None



def view_all_documents(collection):
    try:
        # 获取所有内容
        all_data = collection.get()
        print(f"总文档数量: {len(all_data['ids'])}")
        
        # 打印所有文档信息
        for i, (doc_id, doc, metadata) in enumerate(zip(all_data['ids'], 
                                                      all_data['documents'], 
                                                      all_data['metadatas'])):
            print(f"\n文档 {i+1}:")
            print(f"ID: {doc_id}")
            print(f"来源: {metadata['source']}")
            print(f"分块ID: {metadata['chunk_id']}")
            print(f"内容: {doc[:200]}...")  # 只显示前200个字符
            
        return all_data
    except Exception as e:
        print(f"获取数据时发生错误: {str(e)}")
        return None

def find_similar_documents(collection, threshold=0.95):
    """查找相似度高于阈值的文档对"""
    try:
        # 获取所有文档
        all_data = collection.get()
        similar_pairs = []
        
        # 对每个文档进行相似度查询
        for i, (doc_id, doc) in enumerate(zip(all_data['ids'], all_data['documents'])):
            results = collection.query(
                query_texts=[doc],
                n_results=5  # 获取最相似的5个结果
            )
            
            # 检查相似度高于阈值的文档
            for j, (similar_id, distance) in enumerate(zip(results['ids'][0], results['distances'][0])):
                similarity = 1 - distance
                if similar_id != doc_id and similarity > threshold:
                    similar_pairs.append((doc_id, similar_id, similarity))
        
        return similar_pairs
    except Exception as e:
        print(f"查找相似文档时发生错误: {str(e)}")
        return None






def client_init():
    '''
    初始化chroma客户端，从环境变量获取 OpenAI API Key
    用法：
    client, collection = client_init()
    '''
    # 从环境变量获取 API Key
    api_key = os.getenv("OPENAI_API_KEY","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")
    if not api_key:
        raise ValueError("请设置环境变量 OPENAI_API_KEY")
    
    client = chromadb.PersistentClient(path="db")
    
    # 创建 OpenAI embedding 函数
    openai_ef = embedding_functions.OpenAIEmbeddingFunction(
        api_key=api_key,  # 使用环境变量中的 API Key
        model_name="text-embedding-3-small"
    )
    
    # 使用 OpenAI embedding 获取集合
    collection = client.get_or_create_collection(
        name="raw_data_collection",
        embedding_function=openai_ef
    )
    
    return client, collection


def retrieve_documents(collection, query_text, n_results=5):
    """
    搜索文档并返回按相似度排序的结果
    
    Args:
        collection: ChromaDB集合对象
        query_text: 查询文本
        n_results: 返回结果的数量，默认为5
    
    Returns:
        str: 包含所有检索结果的字符串，每个结果包含文档ID、相似度和内容，按相似度降序排序
        None: 如果查询出错
    """
    try:
        # 执行查询
        results = collection.query(
            query_texts=[query_text],
            n_results=n_results
        )
        
        if not results['documents'][0]:  # 如果没有找到结果
            return f"未找到与查询'{query_text}'相关的文档"
        
        # 整理结果
        search_results = []
        for doc, doc_id, distance in zip(results['documents'][0], 
                                       results['ids'][0],
                                       results['distances'][0]):
            similarity = 1 - distance
            search_results.append((doc_id, similarity, doc))
        
        # 按相似度降序排序
        search_results.sort(key=lambda x: x[1], reverse=True)
        
        # 将结果转换为字符串
        result_text = []
        for i, (doc_id, similarity, content) in enumerate(search_results, 1):
            result_text.append(
                f"结果 {i}:\n"
                f"文档ID: {doc_id}\n"
                f"相似度: {similarity:.4f}\n"
                f"内容: {content}\n"
            )
        
        # 合并所有结果为一个字符串
        return "\n".join(result_text)
        
    except Exception as e:
        print(f"查询时发生错误: {str(e)}")
        return None


if __name__ == "__main__":
    try:
        # 初始化客户端和集合
        client, collection = client_init()
        
        # 测试检索
        if collection:
            results = retrieve_documents(collection, "香港城市大学老师有哪些", n_results=5)
            print(results)
            
    except ValueError as e:
        print(f"错误: {e}")
        print("请确保已设置环境变量 OPENAI_API_KEY")
