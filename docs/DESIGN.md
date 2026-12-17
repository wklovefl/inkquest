# 设计文档（UML）

> 用 VS Code `PlantUML` 插件或 `plantuml.jar` 渲染以下代码块即可得到用例图/类图/时序图/状态图。

## 0. 用例图

```plantuml
@startuml InkQuest Use Case Diagram
left to right direction
skinparam packageStyle rectangle

actor "玩家" as Player
actor "作者 / 上传者" as Author
actor "管理员 / 开发者" as Admin

rectangle "InkQuest 墨案" {
  usecase "浏览书架 / 预置世界" as UC1
  usecase "查看前情提要" as UC2
  usecase "开始调查" as UC3
  usecase "审问角色" as UC4
  usecase "搜索现场 / 获得物证" as UC5
  usecase "出示物证" as UC6
  usecase "推进分幕" as UC7
  usecase "指认凶手" as UC8
  usecase "查看记录 / 导出 Markdown" as UC9
  usecase "导入小说（TXT / MD / MOBI）" as UC10
  usecase "查看编译进度" as UC11
  usecase "分幕校对 / 调整事件" as UC12
  usecase "真相设置（凶手 / 说明）" as UC13
  usecase "重编译 / 清洗人物" as UC14
  usecase "导入立绘 / Ollama 生成 SVG" as UC15
  usecase "查看模型与显存 / 缓存" as UC16
  usecase "预热 / 释放显存" as UC17
}

Player --> UC1
Player --> UC2
Player --> UC3
Player --> UC4
Player --> UC5
Player --> UC6
Player --> UC7
Player --> UC8
Player --> UC9

Author --> UC10
Author --> UC11
Author --> UC12
Author --> UC13
Author --> UC14
Author --> UC15

Admin --> UC16
Admin --> UC17

usecase "输入/输出守卫 + 记忆闸门" as UC4A
UC4 ..> UC4A : <<include>>
usecase "证据门槛校验" as UC8A
UC8 ..> UC8A : <<include>>
usecase "章节切分 / 抽取 / 确定性分幕" as UC10A
UC10 ..> UC10A : <<include>>
usecase "人物清洗 / 侦探身份识别" as UC10B
UC10 ..> UC10B : <<include>>
@enduml
```

## 1. 类图

```plantuml
@startuml InkQuest Class Diagram
skinparam classAttributeIconSize 0
skinparam packageStyle rectangle

package "domain (纯 Pydantic)" {
  class WorldBundle { title; profile; killer; solution }
  class CharacterCard { name; aliases; role; persona; secrets }
  class ClueCard { code; name; description; act_idx; is_key }
  class Beat { who; what; is_secret; is_key; act_idx }
  class Act { idx; title; goal }
  class Secret { content; act_idx; evidence_code; trust_threshold }
}

package "llm (Strategy + Adapter + Decorator)" {
  abstract class LLMClient {
    +provider: str
    +model: str
    +complete(prompt, system, json_schema, temperature, seed, keep_alive)
  }
  class OllamaClient
  class OpenAICompatClient
  class MockClient
  class CachedLLMClient {
    -inner: LLMClient
    -repo: LLMCacheRepo
    +complete(...)
  }
  class LLMFactory { +build_client(spec, role, repo) }
}

package "compiler" {
  class BookCompiler { +compile_text(session, book, progress) }
  class Chunker { +split_chapters(); +chunk_text() }
  abstract class BaseExtractor { #parse(raw); +extract(client, chunk) }
  class CharacterExtractor
  class ClueExtractor
  class BeatExtractor
  class Heuristics { +extract_characters(); +extract_clues(); +extract_beats() }
  class StagePlanner { +detect_profile(); +plan_acts(); +assign_clue_acts() }
  class WorldMerger
}

package "game" {
  class GameService {
    +create_session(book_id)
    +get_state(session_id)
    +chat(session_id, character, text)
    +search(session_id)
    +show_evidence(session_id, character, code)
    +advance(session_id)
    +guess(session_id, name)
  }
  class MemoryRetriever { +visible(book_id, character, act_idx, trust, evidence) }
  class Guardrail <<module>> { +check_input(); +check_output(); +deflection() }
  class NpcAgent { +reply(...) }
}

package "db (Repository)" {
  class Book
  class Character
  class Clue
  class Memory
  class GameSession
  class NpcState
  class DialogueTurn
  class LLMCache
  class CompileJob
}

LLMClient <|-- OllamaClient
LLMClient <|-- OpenAICompatClient
LLMClient <|-- MockClient
LLMClient <|-- CachedLLMClient
CachedLLMClient o-- LLMClient
LLMFactory ..> LLMClient : creates

BookCompiler --> Chunker
BookCompiler --> BaseExtractor
BookCompiler --> Heuristics
BookCompiler --> StagePlanner
BookCompiler --> WorldMerger
BookCompiler ..> WorldBundle : produces
BaseExtractor <|-- CharacterExtractor
BaseExtractor <|-- ClueExtractor
BaseExtractor <|-- BeatExtractor

GameService --> MemoryRetriever
GameService --> NpcAgent
GameService ..> Guardrail
NpcAgent --> LLMClient
GameService --> LLMCache
GameService --> CompileJob
GameService ..> GameSession
@enduml
```

## 2. 时序图：一次审问

```plantuml
@startuml
actor 玩家
participant "FastAPI" as API
participant GameService
participant Guardrail
participant MemoryRetriever
participant NpcAgent
database "DB (memories / turns)" as DB

玩家 -> API : POST /sessions/{id}/chat {character,text}
API -> GameService : chat()
GameService -> Guardrail : check_input(text)
alt 命中剧透/元问题
  Guardrail --> GameService : blocked
  GameService -> DB : 记录 turns(trace)
  GameService --> API : {reply: 挡回话术, blocked:true}
else 正常提问
  GameService -> MemoryRetriever : visible(act_idx, trust, evidence)
  MemoryRetriever -> DB : SELECT memories WHERE act_idx<=current
  MemoryRetriever --> GameService : 可见记忆 + 锁定条数
  GameService -> NpcAgent : reply(persona, memories, trust, panic)
  NpcAgent --> GameService : reply + trace
  GameService -> Guardrail : check_output(未解锁名词)
  GameService -> DB : 更新 trust/panic, 写入 turns
  GameService --> API : {reply, trace, trust, panic}
end
API --> 玩家 : JSON
@enduml
```

## 3. 状态图：分幕推进

```plantuml
@startuml
[*] --> 第一幕 : create_session
第一幕 --> 第二幕 : advance() / 解锁 act_idx=2 的记忆与物证
第二幕 --> 第三幕 : advance()
第三幕 --> 结局 : guess(name) 正确
第三幕 --> 第三幕 : 继续审问 / 出示证据
结局 --> [*]
note right of 第一幕
  玩家只能检索 act_idx <= 1 的记忆
  输出守卫拦截未来物证名
end note
@enduml
```

## 4. 设计模式对照

| 模式 | 位置 | 解决的问题 |
|---|---|---|
| Strategy | `LLMClient` 实现、`StagePlanner` 的三种 profile | 换模型/换作家风格不改调用方 |
| Adapter | `OpenAICompatClient` | 兼容 OpenAI/DeepSeek/Qwen 等 |
| Decorator | `CachedLLMClient` | 零侵入加缓存与命中统计 |
| Template Method | `BaseExtractor.extract()` 固定“提示→调用→校验→重试”骨架 | 复用抽取流程 |
| Facade | `BookCompiler`、`GameService` | 对 API 层隐藏流水线细节 |
| State | 会话 `act_idx` 推进 | 分幕状态与解锁规则 |
| Repository | `db/` + `cache_repo` | 隔离存储，便于换库 |
