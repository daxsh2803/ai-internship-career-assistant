import { StandardJobPosting } from "./m3-types";

export interface PresetCandidate {
  id: string;
  name: string;
  title: string;
  avatar: string;
  profile: {
    candidate_name: string;
    email: string;
    phone: string;
    university_name: string;
    degree_major: string;
    gpa: number;
    graduation_year: number;
    batch: string;
    skills: string[];
    educations: Array<{
      institution_name: string;
      degree: string;
      major: string;
      graduation_year: number;
      gpa: number;
    }>;
    projects: Array<{
      title: string;
      technologies: string[];
      highlights: string[];
    }>;
    work_experiences: Array<{
      company_name: string;
      role_title: string;
      location: string;
      bullets: string[];
      technologies_used: string[];
    }>;
    certifications: string[];
  };
}

const FALLBACK_JOBS: StandardJobPosting[] = [
  {
    id: "job_001",
    job_title: "Generative AI & LLM Engineering Intern",
    company: "Google",
    location: "Mountain View, CA / Hybrid",
    work_mode: "hybrid",
    is_remote: false,
    job_description:
      "Join the Google Cloud AI research and product team to build and evaluate next-generation foundation models, fine-tuning infrastructure, and agentic workflows.",
    responsibilities: [
      "Develop and benchmark retrieval-augmented generation (RAG) pipelines for enterprise search.",
      "Fine-tune open-weight models using LoRA and QLoRA on curated domain datasets.",
      "Implement multi-agent supervisor systems for automated code analysis.",
    ],
    required_skills: [
      "Python",
      "PyTorch",
      "FastAPI",
      "Docker",
      "Git",
      "REST APIs",
    ],
    preferred_skills: [
      "LangChain",
      "PostgreSQL",
      "Kafka",
      "Redis",
      "Kubernetes",
    ],
    qualifications: [
      "Enrolled in B.Tech / B.S. or M.S. in Computer Science or related STEM field.",
      "Hands-on experience building neural network architectures or LLM applications.",
    ],
    experience_requirements: ["0-1 years"],
    education_requirements: ["Bachelor's or Master's in progress"],
    stipend: "$9,500 / month",
    domain: "AI / Machine Learning & GenAI",
    application_deadline: "2026-12-15",
  },
  {
    id: "job_020",
    job_title: "AI Infrastructure & Distributed Systems Intern",
    company: "Meta",
    location: "Menlo Park, CA / On-site",
    work_mode: "on_site",
    is_remote: false,
    job_description:
      "Build high-performance distributed systems powering multi-tenant GPU clusters and large-scale model serving infrastructure.",
    responsibilities: [
      "Optimize low-latency RPC communication across distributed cluster nodes.",
      "Profile and eliminate I/O bottlenecks in training data ingestion pipelines.",
    ],
    required_skills: ["C++", "Python", "Linux", "Docker", "Git"],
    preferred_skills: ["Kafka", "Redis", "FastAPI", "Kubernetes"],
    qualifications: [
      "Strong foundation in data structures, algorithms, and OS systems programming.",
    ],
    experience_requirements: ["0-1 years"],
    education_requirements: ["Bachelor's in CS / EE"],
    stipend: "$9,200 / month",
    domain: "Backend & Distributed Systems",
    application_deadline: "2026-12-20",
  },
  {
    id: "job_027",
    job_title: "Frontend Engineering Intern",
    company: "Vercel",
    location: "San Francisco, CA / Remote",
    work_mode: "remote",
    is_remote: true,
    job_description:
      "Design and build accessible, blazing-fast web experiences for developer platforms and modern AI interfaces.",
    responsibilities: [
      "Build reactive UI components using Next.js App Router and Tailwind CSS.",
      "Ensure web accessibility (WCAG 2.1 AA) and sub-second page performance.",
    ],
    required_skills: [
      "TypeScript",
      "React",
      "Next.js",
      "Tailwind CSS",
      "HTML5/CSS3",
    ],
    preferred_skills: ["Node.js", "GraphQL", "Jest", "Docker"],
    qualifications: [
      "Demonstrated portfolio of responsive web applications and clean UI designs.",
    ],
    experience_requirements: ["0-1 years"],
    education_requirements: ["Pursuing degree in CS or design equivalent"],
    stipend: "$8,500 / month",
    domain: "Full-Stack Web & Applications",
    application_deadline: "2026-12-30",
  },
  {
    id: "job_173",
    job_title: "Cloud & DevOps Engineering Intern",
    company: "Amazon Web Services (AWS)",
    location: "Seattle, WA / Hybrid",
    work_mode: "hybrid",
    is_remote: false,
    job_description:
      "Support core cloud infrastructure automation, CI/CD pipelines, and observability across AWS cloud services.",
    responsibilities: [
      "Author Terraform templates and Helm charts for container orchestration.",
      "Implement automated canary deployment verifications and synthetic monitors.",
    ],
    required_skills: ["Linux", "Docker", "Python", "Git", "Cloud Fundamentals"],
    preferred_skills: ["AWS", "Kubernetes", "Terraform", "CI/CD"],
    qualifications: [
      "Experience with Unix environments and cloud-native architecture patterns.",
    ],
    experience_requirements: ["0-1 years"],
    education_requirements: ["Undergraduate degree in progress"],
    stipend: "$8,800 / month",
    domain: "Cloud, DevOps, Platform & SRE",
    application_deadline: "2026-12-28",
  },
];

let cachedJobs: StandardJobPosting[] | null = null;

export async function loadCuratedJobs(): Promise<StandardJobPosting[]> {
  if (cachedJobs && cachedJobs.length > 0) {
    return cachedJobs;
  }

  if (typeof window !== "undefined") {
    try {
      const response = await fetch("/data/jobs.json");
      if (response.ok) {
        const data = (await response.json()) as StandardJobPosting[];
        if (Array.isArray(data) && data.length > 0) {
          cachedJobs = data;
          return data;
        }
      }
    } catch (_) {}
  }

  cachedJobs = FALLBACK_JOBS;
  return FALLBACK_JOBS;
}
