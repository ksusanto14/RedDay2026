"""
Seed the knowledge graph with 3 domains (US-021).

Domains: software_engineering, data_science, product_management
Each domain has ≥ 50 nodes in a valid DAG (no cycles).

Usage:
    python scripts/seed.py                     # print seed stats
    python scripts/seed.py --output seed.json  # export to JSON
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field


@dataclass
class SeedNode:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    label: str = ""
    domain: str = ""
    depth_level: int = 0
    prerequisites: list[str] = field(default_factory=list)  # list of node IDs


def build_software_engineering() -> list[SeedNode]:
    """Software engineering knowledge graph — 52 nodes."""
    nodes: list[SeedNode] = []
    idx: dict[str, str] = {}  # label → id

    def add(label: str, depth: int, prereqs: list[str] | None = None) -> str:
        node = SeedNode(label=label, domain="software_engineering", depth_level=depth,
                        prerequisites=[idx[p] for p in (prereqs or []) if p in idx])
        nodes.append(node)
        idx[label] = node.id
        return node.id

    # Depth 0 — foundations
    add("Variables and Data Types", 0)
    add("Control Flow (if/else/loops)", 0)
    add("Functions and Scope", 0)
    add("Basic I/O", 0)

    # Depth 1 — core concepts
    add("Arrays and Strings", 1, ["Variables and Data Types", "Control Flow (if/else/loops)"])
    add("Dictionaries and Hash Maps", 1, ["Variables and Data Types"])
    add("Error Handling and Exceptions", 1, ["Functions and Scope"])
    add("File I/O and Serialization", 1, ["Basic I/O", "Error Handling and Exceptions"])
    add("Recursion", 1, ["Functions and Scope", "Control Flow (if/else/loops)"])
    add("Basic Complexity Analysis (Big O)", 1, ["Arrays and Strings"])

    # Depth 2 — data structures
    add("Linked Lists", 2, ["Arrays and Strings", "Recursion"])
    add("Stacks and Queues", 2, ["Arrays and Strings"])
    add("Trees and Binary Trees", 2, ["Linked Lists", "Recursion"])
    add("Graphs (Representation)", 2, ["Dictionaries and Hash Maps", "Arrays and Strings"])
    add("Sorting Algorithms", 2, ["Arrays and Strings", "Basic Complexity Analysis (Big O)"])
    add("Searching Algorithms", 2, ["Arrays and Strings", "Basic Complexity Analysis (Big O)"])

    # Depth 3 — algorithms
    add("BFS and DFS", 3, ["Graphs (Representation)", "Stacks and Queues"])
    add("Dynamic Programming", 3, ["Recursion", "Basic Complexity Analysis (Big O)"])
    add("Greedy Algorithms", 3, ["Sorting Algorithms"])
    add("Hash Table Internals", 3, ["Dictionaries and Hash Maps", "Basic Complexity Analysis (Big O)"])
    add("Binary Search Trees", 3, ["Trees and Binary Trees", "Searching Algorithms"])

    # Depth 2 — OOP & design
    add("Object-Oriented Programming", 2, ["Functions and Scope"])
    add("Classes and Inheritance", 2, ["Object-Oriented Programming"])
    add("Interfaces and Abstract Classes", 2, ["Classes and Inheritance"])
    add("Design Patterns (Creational)", 3, ["Interfaces and Abstract Classes"])
    add("Design Patterns (Structural)", 3, ["Interfaces and Abstract Classes"])
    add("Design Patterns (Behavioral)", 3, ["Interfaces and Abstract Classes"])
    add("SOLID Principles", 3, ["Classes and Inheritance"])

    # Depth 3 — systems
    add("HTTP and REST APIs", 2, ["Dictionaries and Hash Maps", "File I/O and Serialization"])
    add("SQL and Relational Databases", 2, ["Dictionaries and Hash Maps"])
    add("NoSQL Databases", 3, ["SQL and Relational Databases"])
    add("Database Indexing", 3, ["SQL and Relational Databases", "Basic Complexity Analysis (Big O)"])
    add("Authentication and Authorization", 3, ["HTTP and REST APIs"])
    add("API Design Best Practices", 3, ["HTTP and REST APIs", "SOLID Principles"])

    # Depth 4 — advanced
    add("Concurrency and Threading", 3, ["Functions and Scope", "Error Handling and Exceptions"])
    add("Async Programming", 3, ["Concurrency and Threading"])
    add("Message Queues", 4, ["Async Programming", "HTTP and REST APIs"])
    add("Caching Strategies", 4, ["HTTP and REST APIs", "Hash Table Internals"])
    add("Containerization (Docker)", 3, ["File I/O and Serialization"])
    add("CI/CD Pipelines", 4, ["Containerization (Docker)"])
    add("Cloud Infrastructure Basics", 3, ["HTTP and REST APIs"])
    add("Microservices Architecture", 4, ["API Design Best Practices", "Message Queues", "Containerization (Docker)"])

    # Depth 4 — testing & quality
    add("Unit Testing", 2, ["Functions and Scope", "Error Handling and Exceptions"])
    add("Integration Testing", 3, ["Unit Testing", "SQL and Relational Databases"])
    add("Test-Driven Development", 3, ["Unit Testing"])
    add("Code Review Best Practices", 3, ["SOLID Principles"])
    add("Debugging Strategies", 2, ["Error Handling and Exceptions"])
    add("Logging and Observability", 3, ["Debugging Strategies", "HTTP and REST APIs"])
    add("Performance Profiling", 4, ["Basic Complexity Analysis (Big O)", "Logging and Observability"])

    # Depth 4-5 — architecture
    add("System Design Fundamentals", 4, ["Microservices Architecture", "Caching Strategies", "Database Indexing"])
    add("Load Balancing", 4, ["HTTP and REST APIs", "Cloud Infrastructure Basics"])
    add("Event-Driven Architecture", 4, ["Message Queues", "Design Patterns (Behavioral)"])
    add("Security Best Practices", 4, ["Authentication and Authorization", "SQL and Relational Databases"])

    return nodes


def build_data_science() -> list[SeedNode]:
    """Data science knowledge graph — 52 nodes."""
    nodes: list[SeedNode] = []
    idx: dict[str, str] = {}

    def add(label: str, depth: int, prereqs: list[str] | None = None) -> str:
        node = SeedNode(label=label, domain="data_science", depth_level=depth,
                        prerequisites=[idx[p] for p in (prereqs or []) if p in idx])
        nodes.append(node)
        idx[label] = node.id
        return node.id

    # Depth 0 — math foundations
    add("Basic Statistics (Mean, Median, Mode)", 0)
    add("Probability Fundamentals", 0)
    add("Linear Algebra Basics (Vectors, Matrices)", 0)
    add("Calculus Basics (Derivatives)", 0)

    # Depth 1 — applied math
    add("Distributions (Normal, Binomial, Poisson)", 1, ["Probability Fundamentals", "Basic Statistics (Mean, Median, Mode)"])
    add("Hypothesis Testing", 1, ["Distributions (Normal, Binomial, Poisson)"])
    add("Correlation and Covariance", 1, ["Basic Statistics (Mean, Median, Mode)", "Linear Algebra Basics (Vectors, Matrices)"])
    add("Matrix Operations", 1, ["Linear Algebra Basics (Vectors, Matrices)"])
    add("Partial Derivatives and Gradients", 1, ["Calculus Basics (Derivatives)", "Linear Algebra Basics (Vectors, Matrices)"])

    # Depth 1 — programming
    add("Python for Data Science", 1)
    add("NumPy Fundamentals", 1, ["Python for Data Science", "Linear Algebra Basics (Vectors, Matrices)"])
    add("Pandas DataFrames", 1, ["Python for Data Science"])

    # Depth 2 — data handling
    add("Data Cleaning and Preprocessing", 2, ["Pandas DataFrames"])
    add("Exploratory Data Analysis", 2, ["Data Cleaning and Preprocessing", "Basic Statistics (Mean, Median, Mode)"])
    add("Data Visualization (Matplotlib/Seaborn)", 2, ["Pandas DataFrames", "Exploratory Data Analysis"])
    add("Feature Engineering", 2, ["Data Cleaning and Preprocessing", "Correlation and Covariance"])
    add("Handling Missing Data", 2, ["Data Cleaning and Preprocessing", "Basic Statistics (Mean, Median, Mode)"])
    add("SQL for Data Analysis", 1, ["Pandas DataFrames"])

    # Depth 2 — core ML
    add("Linear Regression", 2, ["Partial Derivatives and Gradients", "Correlation and Covariance"])
    add("Logistic Regression", 2, ["Linear Regression", "Probability Fundamentals"])
    add("Cost Functions and Optimization", 2, ["Partial Derivatives and Gradients", "Linear Regression"])
    add("Gradient Descent", 2, ["Cost Functions and Optimization"])
    add("Overfitting and Regularization", 2, ["Linear Regression", "Hypothesis Testing"])
    add("Cross-Validation", 2, ["Overfitting and Regularization"])

    # Depth 3 — ML algorithms
    add("Decision Trees", 3, ["Feature Engineering", "Logistic Regression"])
    add("Random Forests", 3, ["Decision Trees"])
    add("Gradient Boosting (XGBoost)", 3, ["Random Forests", "Gradient Descent"])
    add("Support Vector Machines", 3, ["Linear Algebra Basics (Vectors, Matrices)", "Cost Functions and Optimization"])
    add("K-Nearest Neighbors", 3, ["Feature Engineering"])
    add("K-Means Clustering", 3, ["Linear Algebra Basics (Vectors, Matrices)", "Feature Engineering"])
    add("Dimensionality Reduction (PCA)", 3, ["Matrix Operations", "Correlation and Covariance"])
    add("Evaluation Metrics (Precision, Recall, F1)", 3, ["Logistic Regression", "Cross-Validation"])

    # Depth 3 — practical
    add("Scikit-learn Pipeline", 3, ["Cross-Validation", "Feature Engineering"])
    add("Hyperparameter Tuning", 3, ["Cross-Validation", "Scikit-learn Pipeline"])
    add("A/B Testing", 3, ["Hypothesis Testing", "Basic Statistics (Mean, Median, Mode)"])
    add("Time Series Basics", 3, ["Pandas DataFrames", "Linear Regression"])

    # Depth 4 — deep learning
    add("Neural Network Fundamentals", 4, ["Gradient Descent", "Matrix Operations"])
    add("Backpropagation", 4, ["Neural Network Fundamentals", "Partial Derivatives and Gradients"])
    add("CNNs for Computer Vision", 4, ["Neural Network Fundamentals"])
    add("RNNs and Sequence Models", 4, ["Neural Network Fundamentals", "Time Series Basics"])
    add("Transfer Learning", 4, ["CNNs for Computer Vision"])
    add("Transformer Architecture", 4, ["RNNs and Sequence Models", "Matrix Operations"])
    add("LLM Fine-Tuning", 5, ["Transformer Architecture"])
    add("RAG (Retrieval-Augmented Generation)", 5, ["Transformer Architecture", "SQL for Data Analysis"])

    # Depth 4 — deployment
    add("Model Serialization and Serving", 4, ["Scikit-learn Pipeline"])
    add("MLOps Fundamentals", 4, ["Model Serialization and Serving"])
    add("Feature Stores", 4, ["Feature Engineering", "MLOps Fundamentals"])
    add("Model Monitoring and Drift Detection", 4, ["Evaluation Metrics (Precision, Recall, F1)", "MLOps Fundamentals"])
    add("Experiment Tracking (MLflow)", 4, ["Hyperparameter Tuning", "MLOps Fundamentals"])

    # Depth 5 — advanced
    add("Bayesian Methods", 4, ["Probability Fundamentals", "Hypothesis Testing"])
    add("Causal Inference", 4, ["A/B Testing", "Linear Regression"])
    add("Reinforcement Learning Basics", 5, ["Neural Network Fundamentals", "Probability Fundamentals"])

    return nodes


def build_product_management() -> list[SeedNode]:
    """Product management knowledge graph — 50 nodes."""
    nodes: list[SeedNode] = []
    idx: dict[str, str] = {}

    def add(label: str, depth: int, prereqs: list[str] | None = None) -> str:
        node = SeedNode(label=label, domain="product_management", depth_level=depth,
                        prerequisites=[idx[p] for p in (prereqs or []) if p in idx])
        nodes.append(node)
        idx[label] = node.id
        return node.id

    # Depth 0 — foundations
    add("What is Product Management", 0)
    add("Product vs. Project Management", 0)
    add("Customer-Centric Thinking", 0)
    add("Business Model Basics", 0)

    # Depth 1 — discovery
    add("User Research Methods", 1, ["Customer-Centric Thinking"])
    add("User Personas", 1, ["User Research Methods"])
    add("Jobs To Be Done (JTBD)", 1, ["Customer-Centric Thinking"])
    add("Problem vs. Solution Space", 1, ["What is Product Management"])
    add("Market Sizing (TAM/SAM/SOM)", 1, ["Business Model Basics"])
    add("Competitive Analysis", 1, ["Market Sizing (TAM/SAM/SOM)"])

    # Depth 2 — strategy
    add("Product Vision and Mission", 2, ["What is Product Management", "Business Model Basics"])
    add("Product Strategy Frameworks", 2, ["Product Vision and Mission", "Competitive Analysis"])
    add("OKRs and Goal Setting", 2, ["Product Vision and Mission"])
    add("Prioritization Frameworks (RICE, MoSCoW)", 2, ["Product Strategy Frameworks"])
    add("Opportunity Assessment", 2, ["Jobs To Be Done (JTBD)", "Market Sizing (TAM/SAM/SOM)"])
    add("Product-Market Fit", 2, ["Opportunity Assessment", "User Research Methods"])

    # Depth 2 — execution
    add("User Stories and Acceptance Criteria", 2, ["User Personas", "Problem vs. Solution Space"])
    add("Product Requirements Documents", 2, ["User Stories and Acceptance Criteria"])
    add("Wireframing and Prototyping", 2, ["User Stories and Acceptance Criteria"])
    add("MVP Definition", 2, ["Prioritization Frameworks (RICE, MoSCoW)", "Product-Market Fit"])
    add("Agile and Scrum Basics", 1, ["Product vs. Project Management"])
    add("Sprint Planning", 2, ["Agile and Scrum Basics", "User Stories and Acceptance Criteria"])
    add("Backlog Management", 2, ["Sprint Planning", "Prioritization Frameworks (RICE, MoSCoW)"])

    # Depth 3 — analytics
    add("Product Metrics (North Star, KPIs)", 3, ["OKRs and Goal Setting"])
    add("Funnel Analysis", 3, ["Product Metrics (North Star, KPIs)"])
    add("Cohort Analysis", 3, ["Product Metrics (North Star, KPIs)"])
    add("A/B Testing for Product", 3, ["Product Metrics (North Star, KPIs)", "MVP Definition"])
    add("Data-Driven Decision Making", 3, ["Funnel Analysis", "Cohort Analysis"])
    add("Customer Feedback Loops", 3, ["User Research Methods", "Product Metrics (North Star, KPIs)"])
    add("NPS and Customer Satisfaction", 3, ["Customer Feedback Loops"])

    # Depth 3 — design & UX
    add("UX Fundamentals", 2, ["Customer-Centric Thinking"])
    add("Usability Testing", 3, ["UX Fundamentals", "Wireframing and Prototyping"])
    add("Information Architecture", 3, ["UX Fundamentals"])
    add("Accessibility (a11y)", 3, ["UX Fundamentals"])
    add("Design Systems", 3, ["UX Fundamentals", "Information Architecture"])

    # Depth 3 — stakeholder management
    add("Stakeholder Mapping", 2, ["What is Product Management"])
    add("Cross-Functional Collaboration", 3, ["Stakeholder Mapping", "Agile and Scrum Basics"])
    add("Executive Communication", 3, ["Stakeholder Mapping", "Product Metrics (North Star, KPIs)"])
    add("Roadmap Communication", 3, ["Product Strategy Frameworks", "Executive Communication"])

    # Depth 4 — advanced
    add("Product-Led Growth (PLG)", 4, ["Product-Market Fit", "Funnel Analysis"])
    add("Pricing Strategy", 4, ["Business Model Basics", "Market Sizing (TAM/SAM/SOM)", "A/B Testing for Product"])
    add("Platform and Ecosystem Thinking", 4, ["Product Strategy Frameworks"])
    add("Technical Debt Management", 4, ["Backlog Management", "Cross-Functional Collaboration"])
    add("Release Management", 3, ["Sprint Planning"])
    add("Feature Flags and Experimentation", 4, ["Release Management", "A/B Testing for Product"])
    add("Growth Loops", 4, ["Product-Led Growth (PLG)", "Funnel Analysis"])
    add("Monetization Models", 4, ["Pricing Strategy", "Business Model Basics"])
    add("International Product Expansion", 4, ["Market Sizing (TAM/SAM/SOM)", "Pricing Strategy"])
    add("Product Analytics Tools", 3, ["Data-Driven Decision Making"])
    add("AI/ML Product Integration", 4, ["Product Requirements Documents", "Data-Driven Decision Making"])

    return nodes


def validate_dag(nodes: list[SeedNode]) -> bool:
    """Verify the knowledge graph is a valid DAG (no cycles)."""
    ids = {n.id for n in nodes}
    adj: dict[str, list[str]] = {n.id: n.prerequisites for n in nodes}

    # Kahn's algorithm for topological sort
    in_degree: dict[str, int] = {n.id: 0 for n in nodes}
    for node in nodes:
        for prereq in node.prerequisites:
            if prereq in ids:
                in_degree[node.id] = in_degree.get(node.id, 0)

    # Recount properly
    in_degree = {n.id: 0 for n in nodes}
    for n in nodes:
        for p in n.prerequisites:
            in_degree[n.id] += 1

    queue = [nid for nid, deg in in_degree.items() if deg == 0]
    visited = 0

    while queue:
        current = queue.pop(0)
        visited += 1
        for n in nodes:
            if current in n.prerequisites:
                in_degree[n.id] -= 1
                if in_degree[n.id] == 0:
                    queue.append(n.id)

    return visited == len(nodes)


def get_all_seed_nodes() -> list[SeedNode]:
    """Return all seed nodes for all domains."""
    return (
        build_software_engineering()
        + build_data_science()
        + build_product_management()
    )


if __name__ == "__main__":
    import sys

    all_nodes = get_all_seed_nodes()
    domains = {}
    for n in all_nodes:
        domains.setdefault(n.domain, []).append(n)

    print("=== ACE Knowledge Graph Seed Data ===\n")
    for domain, nodes in domains.items():
        valid = validate_dag(nodes)
        print(f"  {domain}: {len(nodes)} nodes | DAG valid: {valid}")

    print(f"\n  Total: {len(all_nodes)} nodes")

    if "--output" in sys.argv:
        idx = sys.argv.index("--output")
        outfile = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else "seed.json"
        data = [
            {"id": n.id, "label": n.label, "domain": n.domain,
             "depth_level": n.depth_level, "prerequisites": n.prerequisites}
            for n in all_nodes
        ]
        with open(outfile, "w") as f:
            json.dump(data, f, indent=2)
        print(f"\n  Written to {outfile}")
