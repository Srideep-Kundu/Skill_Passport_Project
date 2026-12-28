import { useRef, useState } from "react";
import { ArrowRight } from "lucide-react";
import { useTheme } from "../theme/ThemeContext";
import { getBrandLogoSrc } from "../components/BrandLogo";
import { ThemeToggle } from "../components/ThemeToggle";

interface LandingPageLightProps {
  onOpenAuth: (
    mode?: "login" | "register" | "forgot_password" | "reset_password",
    role?: "student" | "recruiter" | "academician" | "institution"
  ) => void;
}

const PERSPECTIVES = [
  {
    title: "Students",
    quote: "Show what you can do.",
    img: "/reference-assets/perspective-students.png",
  },
  {
    title: "Recruiters",
    quote: "See the evidence behind the match.",
    img: "/reference-assets/perspective-recruiters.png",
  },
  {
    title: "Training providers",
    quote: "Teach to the competency gap.",
    img: "/reference-assets/perspective-training.png",
  },
  {
    title: "Institutions",
    quote: "Understand cohort readiness.",
    img: "/reference-assets/perspective-institutions.png",
  },
] as const;

export function LandingPageLight({ onOpenAuth }: LandingPageLightProps) {
  const { isDarkMode } = useTheme();
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [filmPlaying, setFilmPlaying] = useState(true);

  const brandMark = (
    <img
      src={getBrandLogoSrc(isDarkMode)}
      alt="Lumina Intel Logo"
      className="h-7 w-7 object-contain bg-transparent shrink-0"
    />
  );

  const footerBrandMark = (
    <img
      src={getBrandLogoSrc(isDarkMode)}
      alt="Lumina Intel Logo"
      className="h-6 w-6 object-contain bg-transparent shrink-0"
    />
  );

  const toggleFilm = () => {
    const v = videoRef.current;
    if (!v) return;
    if (v.paused) {
      void v.play();
      setFilmPlaying(true);
    } else {
      v.pause();
      setFilmPlaying(false);
    }
  };

  return (
    <div className="lumina-land-light" id="home">
      {/* Top Navbar (exact reference layout, borderless transparent over canvas) */}
      <div className="lumina-horizon-stage">
        <nav className="lumina-land-nav" aria-label="Main navigation">
          <a
            href="#home"
            className="flex items-center gap-2.5 justify-self-start text-[#181818] no-underline"
          >
            {brandMark}
            <span className="text-[19px] font-medium tracking-[-0.04em]">Lumina Intel</span>
          </a>

          <div className="lumina-land-links">
            <a href="#home">Home</a>
            <a href="#passport">Skill Passport</a>
            <a href="#roadmap">Roadmap</a>
            <a href="#people">Ecosystem</a>
          </div>

          <div className="justify-self-end flex items-center gap-3">
            <button
              type="button"
              onClick={() => onOpenAuth("login")}
              className="text-[13.5px] font-medium text-[#181818]/80 hover:text-[#036873] px-2.5 py-1.5 rounded-full transition-colors cursor-pointer bg-transparent border-0"
            >
              Sign in
            </button>
            <ThemeToggle />
          </div>
        </nav>

        {/* Hero Section */}
        <section className="lumina-land-intro">
          <div>
            <small className="block text-[13px] font-medium tracking-[0.01em] text-[#181818]/80">
              Evidence-backed skill intelligence
            </small>
            <h1>Turn your skills into a career plan.</h1>
          </div>

          <aside className="flex flex-col gap-5 pb-1 max-w-[410px]">
            <p className="text-[16px] leading-[1.55] text-[#505050]">
              Build a verified Skill Passport. Understand where you stand, what to learn next, and
              how to show the work behind your skills.
            </p>
            <button
              type="button"
              onClick={() => onOpenAuth("register")}
              className="lm-invert-ref self-start"
            >
              <span className="lm-arrow" aria-hidden="true">
                <ArrowRight className="h-[18px] w-[18px]" strokeWidth={2.2} />
              </span>
              <span className="lm-word">Build your Skill Passport</span>
            </button>
          </aside>
        </section>

        {/* Our Process Heading */}
        <div className="text-center px-6 pt-10 pb-12 space-y-2">
          <small className="block text-[13px] font-medium text-[#181818]/75">
            From evidence to opportunity
          </small>
          <h2 className="text-[clamp(36px,4.2vw,64px)] text-[#181818]">Our process</h2>
        </div>
      </div>

      {/* Feature 01: Skill Passport */}
      <section
        id="passport"
        className="mx-[6vw] grid grid-cols-1 lg:grid-cols-[1.65fr_1fr] items-stretch"
      >
        <div className="lumina-land-art">
          <div className="lumina-land-orbit" aria-hidden="true" />
          <div className="lumina-land-doc">
            <small className="text-[11px] font-medium tracking-[0.08em] text-[#536664]">
              DIGITAL SKILL PASSPORT
            </small>
            <h3 className="text-[clamp(22px,2.5vw,36px)] mt-4 mb-3 normal-case tracking-[-0.03em]">
              Retail demand analysis
            </h3>
            <hr className="border-0 border-t border-[#CDDED9] my-4" />
            <p className="text-[14px] text-[#536664]">Project evidence · Python competency</p>
            <hr className="border-0 border-t border-[#CDDED9] my-4" />
            <span className="inline-flex items-center gap-1.5 text-[12px] font-semibold tracking-[0.04em] text-[#036873]">
              ✓ VERIFIED EVIDENCE
            </span>
          </div>
        </div>

        <div className="flex flex-col justify-center gap-4 px-0 lg:px-[3.5vw] py-10 lg:py-8">
          <span className="text-[13px] font-semibold text-[#036873]">01</span>
          <h3 className="text-[clamp(26px,3.1vw,46px)] text-[#181818]">
            Show the work behind your skills.
          </h3>
          <p className="text-[15.5px] leading-[1.6] text-[#505050] max-w-[390px]">
            Add projects, assessments and credentials. Show the evidence behind each competency.
          </p>
          <div className="flex flex-wrap gap-2 pt-1">
            <span className="border border-[#CDDED9] bg-[#FEFEFC]/80 px-2.5 py-1 text-[11px] text-[#536664] rounded-sm">
              Verified evidence
            </span>
            <span className="border border-[#CDDED9] bg-[#FEFEFC]/80 px-2.5 py-1 text-[11px] text-[#536664] rounded-sm">
              Skill Passport
            </span>
          </div>
        </div>
      </section>

      {/* Feature 02: Roadmap */}
      <section
        id="roadmap"
        className="mx-[6vw] grid grid-cols-1 lg:grid-cols-[1fr_1.65fr] items-stretch"
      >
        <div className="order-2 lg:order-1 flex flex-col justify-center gap-4 px-0 lg:px-[3.5vw] py-10 lg:py-8">
          <span className="text-[13px] font-semibold text-[#036873]">02</span>
          <h3 className="text-[clamp(26px,3.1vw,46px)] text-[#181818]">Know what to learn next.</h3>
          <p className="text-[15.5px] leading-[1.6] text-[#505050] max-w-[390px]">
            Identify competency gaps and turn them into a personalised career roadmap.
          </p>
          <div className="flex flex-wrap gap-2 pt-1">
            <span className="border border-[#CDDED9] bg-[#FEFEFC]/80 px-2.5 py-1 text-[11px] text-[#536664] rounded-sm">
              Competency gaps
            </span>
            <span className="border border-[#CDDED9] bg-[#FEFEFC]/80 px-2.5 py-1 text-[11px] text-[#536664] rounded-sm">
              Personalised roadmap
            </span>
          </div>
        </div>

        <div className="order-1 lg:order-2 lumina-land-art is-olive">
          <div className="lumina-land-orbit" aria-hidden="true" />
          <div className="lumina-land-road">
            <div>✓ Python fundamentals</div>
            <div>○ Practice SQL window functions</div>
            <div>○ Present a data analysis project</div>
          </div>
        </div>
      </section>

      {/* Center Action: Sliding Double-Arrow */}
      <div className="text-center py-14 sm:py-16">
        <button
          type="button"
          onClick={() => onOpenAuth("login")}
          className="lm-industrial-ref"
        >
          <span>Explore Lumina Intel</span>
          <span className="lm-arrow" aria-hidden="true">
            <ArrowRight strokeWidth={2.2} />
            <ArrowRight strokeWidth={2.2} />
          </span>
        </button>
      </div>

      {/* Career Readiness Film Showcase */}
      <section
        aria-label="Career readiness film"
        className="relative min-h-[68vh] w-full overflow-hidden bg-[#181818] text-[#F2F2F2] flex flex-col justify-center items-center px-[6vw] py-20"
      >
        <video
          ref={videoRef}
          autoPlay
          muted
          loop
          playsInline
          preload="metadata"
          aria-label="Lumina Intel teaser"
          src={
            isDarkMode
              ? "/reference-assets/landing-film-teal.mp4"
              : "/reference-assets/landing-film.mp4"
          }
          className="absolute inset-0 h-full w-full object-cover opacity-55"
        />
        <div
          className="absolute inset-0 bg-gradient-to-t from-[#181818]/90 via-[#181818]/45 to-[#181818]/70"
          aria-hidden="true"
        />

        <div className="relative z-10 text-center max-w-[920px] space-y-6">
          <small className="block text-[13px] font-medium tracking-[0.04em] text-[#D8F2ED]">
            Career readiness
          </small>
          <h2 className="text-[clamp(38px,5.2vw,72px)] text-white">Evidence into action.</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-6">
            {[
              { n: "01", label: "Verify your skills" },
              { n: "02", label: "Identify the gaps" },
              { n: "03", label: "Build your roadmap" },
            ].map((item) => (
              <div
                key={item.n}
                className="bg-[#181818]/75 backdrop-blur-sm border-t border-white/25 px-6 py-5 text-left"
              >
                <strong className="block text-[clamp(34px,4vw,58px)] font-normal text-[#73D9CF] leading-none mb-2">
                  {item.n}
                </strong>
                <span className="text-[14px] text-[#F2F2F2]/90">{item.label}</span>
              </div>
            ))}
          </div>
        </div>

        <button
          type="button"
          onClick={toggleFilm}
          className="absolute right-6 bottom-6 z-10 rounded-full border border-white/30 bg-[#181818]/70 backdrop-blur-sm px-4 py-2 text-[12px] font-medium text-white hover:bg-[#181818] cursor-pointer transition-colors"
        >
          {filmPlaying ? "Pause film" : "Play film"}
        </button>
      </section>

      {/* Four Perspectives Gallery */}
      <div id="people" className="text-center px-6 pt-20 pb-10 space-y-3">
        <small className="block text-[13px] font-medium text-[#536664]">Academia × industry</small>
        <h2 className="text-[clamp(34px,4.1vw,60px)] text-[#181818]">
          One record.
          <br />
          Four perspectives.
        </h2>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6 w-[88%] max-w-[1440px] mx-auto pb-20">
        {PERSPECTIVES.map((item) => (
          <article key={item.title} className="lumina-gallery-card" tabIndex={0}>
            <div className="portrait-wrap">
              <img src={item.img} alt={item.title} />
              <div className="gallery-overlay">
                <p className="text-[18px] font-medium leading-snug">{item.quote}</p>
              </div>
            </div>
            <h3 className="text-[clamp(16px,1.35vw,21px)] text-[#181818] pt-3 pb-0.5">
              {item.title}
            </h3>
            <small className="text-[11px] text-[#686866] font-normal">Stakeholder perspective</small>
          </article>
        ))}
      </div>

      {/* Final Dark CTA */}
      <section className="bg-[#181818] text-white px-[6vw] py-20 sm:py-24 space-y-6">
        <small className="block text-[12px] tracking-[0.1em] text-[#73D9CF]">YOUR NEXT STEP</small>
        <h2 className="text-[clamp(44px,7vw,108px)] text-white leading-[0.95]">
          Build on what you know.
        </h2>
        <p className="text-[16px] text-white/75 max-w-[440px]">
          Turn evidence into opportunity with Lumina Intel.
        </p>
        <div className="pt-2">
          <button
            type="button"
            onClick={() => onOpenAuth("register")}
            className="lm-invert-ref is-dark"
          >
            <span className="lm-arrow" aria-hidden="true">
              <ArrowRight className="h-[18px] w-[18px]" strokeWidth={2.2} />
            </span>
            <span className="lm-word">Get Started</span>
          </button>
        </div>
      </section>

      {/* Clean Minimal Footer */}
      <footer className="bg-[#F0F7F4] border-t border-[#CDDED9] px-[6vw] py-12 text-[#181818]">
        <div className="flex flex-wrap items-center justify-between gap-6">
          <a href="#home" className="flex items-center gap-2.5 text-[#181818] no-underline">
            {footerBrandMark}
            <span className="text-[18px] font-medium tracking-[-0.04em]">Lumina Intel</span>
          </a>
          <div className="flex items-center gap-6 text-[13.5px] text-[#536664]">
            <a href="#passport" className="hover:text-[#036873] no-underline">
              Skill Passport
            </a>
            <a href="#roadmap" className="hover:text-[#036873] no-underline">
              Roadmap
            </a>
            <a href="#people" className="hover:text-[#036873] no-underline">
              Ecosystem
            </a>
          </div>
        </div>
        <p className="mt-6 text-[13px] text-[#686866]">Evidence-backed skill intelligence.</p>
      </footer>
    </div>
  );
}
