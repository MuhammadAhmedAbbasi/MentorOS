import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  Check,
  ChevronRight,
  Compass,
  CornerDownRight,
  Menu,
  MoveUpRight,
} from "lucide-react";
import { Brand } from "@/components/brand";
import { LearningMap } from "@/components/learning-map";
import { AccountLink } from "@/components/account-link";
import { Reveal } from "@/components/reveal";

export default function Home() {
  return (
    <div className="landing">
      <header className="site-header">
        <Brand light />
        <nav aria-label="Main navigation">
          <a href="#product">The experience</a>
          <a href="#how-it-works">How it works</a>
          <Link href="/preview">
            Explore the workspace <ArrowUpRight size={13} />
          </Link>
        </nav>
        <div className="nav-actions">
          <AccountLink className="sign-in-link">Sign in</AccountLink>
          <AccountLink register className="button button-small button-white">
            Start learning <ArrowUpRight size={14} />
          </AccountLink>
        </div>
        <details className="mobile-menu">
          <summary aria-label="Open navigation">
            <Menu size={22} />
          </summary>
          <nav>
            <a href="#product">The experience</a>
            <a href="#how-it-works">How it works</a>
            <Link href="/preview">Workspace preview</Link>
            <AccountLink>Sign in</AccountLink>
          </nav>
        </details>
      </header>
      <main id="main">
        <section className="hero page-width">
          <Reveal className="hero-copy">
            <div className="eyebrow">
              <span className="status-dot" /> A MORE PERSONAL WAY TO LEARN
            </div>
            <h1>
              Not just an answer.
              <br />A way to <em>understand.</em>
            </h1>
            <p className="hero-description">
              Every student thinks differently. Make room for your questions,
              find the missing pieces, and build understanding one idea at a
              time.
            </p>
            <div className="hero-actions">
              <Link
                href="/sign-in?mode=register"
                className="button button-blue"
              >
                Find your starting point <ArrowUpRight size={17} />
              </Link>
              <Link href="/preview" className="text-button">
                Step inside{" "}
                <span>
                  <ArrowRight size={17} />
                </span>
              </Link>
            </div>
            <div className="hero-footnote">
              <span className="mini-orbit" aria-hidden="true">
                m
              </span>
              <span>
                Built around your learning.
                <br />
                <strong>Grounded in real evidence.</strong>
              </span>
            </div>
          </Reveal>
          <Reveal className="hero-art" delay={0.15}>
            <LearningMap />
          </Reveal>
        </section>
        <div className="capability-strip page-width">
          <span>LESS GUESSWORK. MORE UNDERSTANDING.</span>
          <div>
            <span>
              <Check size={14} /> Guided fractions learning
            </span>
            <span>
              <Check size={14} /> Verified exercises
            </span>
            <span>
              <Check size={14} /> Your own learning history
            </span>
          </div>
        </div>
        <section id="product" className="experience-section page-width">
          <Reveal className="section-heading">
            <div className="eyebrow muted">01 / THE LEARNING EXPERIENCE</div>
            <div>
              <h2>
                A little less lost.
                <br />
                <em>A lot more possible.</em>
              </h2>
              <p>
                A thoughtful space for the moment between
                <br className="desktop-break" /> “I don’t get it” and “I see it
                now.”
              </p>
            </div>
          </Reveal>
          <Reveal className="product-window">
            <div className="window-toolbar">
              <div className="window-dots">
                <i />
                <i />
                <i />
              </div>
              <span>YOUR SPACE TO THINK</span>
              <Link href="/preview">
                Explore the interactive preview <ArrowUpRight size={14} />
              </Link>
            </div>
            <div className="product-preview">
              <aside className="preview-sidebar">
                <Brand />
                <div className="preview-nav">
                  <span>YOUR LEARNING</span>
                  <div>
                    <Compass size={16} /> Overview
                  </div>
                  <div className="current">
                    <span className="little-star">✳</span> AI Teacher{" "}
                    <ChevronRight size={13} />
                  </div>
                  <div>
                    <span className="preview-line-icon" /> My progress
                  </div>
                </div>
                <div className="preview-topic">
                  CURRENT TOPIC<strong>Making sense of fractions</strong>
                  <span>
                    <i /> Authored teaching
                  </span>
                </div>
              </aside>
              <div className="preview-conversation">
                <div className="preview-breadcrumb">
                  Mathematics <ChevronRight size={12} /> Fractions
                </div>
                <span className="preview-note">
                  ILLUSTRATIVE PRODUCT PREVIEW
                </span>
                <h3>
                  Let’s make the
                  <br />
                  <em>pieces fit.</em>
                </h3>
                <div className="student-bubble">
                  Why do fractions need the same denominator?
                </div>
                <div className="teaching-snippet">
                  <span className="teacher-icon">m</span>
                  <div>
                    <strong>
                      Think of the denominator as the size of the piece.
                    </strong>
                    <p>
                      To combine pieces, we first need them to be the same size.
                      Rewriting a fraction changes its pieces, not its amount.
                    </p>
                    <div className="visual-fractions">
                      <span>
                        <i className="half" />
                        <b>½</b>
                      </span>
                      <span className="fraction-equals">=</span>
                      <span>
                        <i className="quarters" />
                        <b>²⁄₄</b>
                      </span>
                    </div>
                  </div>
                </div>
                <Link href="/preview" className="preview-composer">
                  Bring your next question <ArrowUpRight size={17} />
                </Link>
              </div>
              <aside className="preview-context">
                <span>THE BIG PICTURE</span>
                <h4>
                  One idea.
                  <br />A stronger foundation.
                </h4>
                <div className="context-stack">
                  <i />
                  <i />
                  <i />
                  <i />
                </div>
                <div className="context-list">
                  <span>
                    <Check size={13} /> Explore the concept
                  </span>
                  <span>
                    <CornerDownRight size={13} /> Try an authored exercise
                  </span>
                  <span>
                    <CornerDownRight size={13} /> See verified feedback
                  </span>
                </div>
                <small>
                  Illustration only.
                  <br />
                  No student progress is shown.
                </small>
              </aside>
            </div>
          </Reveal>
        </section>
        <section id="how-it-works" className="how-section page-width">
          <Reveal className="how-intro">
            <div className="eyebrow muted">02 / A THOUGHTFUL LEARNING LOOP</div>
            <h2>
              Good questions.
              <br />
              <em>Stronger foundations.</em>
            </h2>
            <p>
              Teaching, practice, and evidence belong in the same conversation.
              Each has a different job.
            </p>
            <Link href="/preview" className="text-button">
              See how it feels{" "}
              <span>
                <ArrowUpRight size={17} />
              </span>
            </Link>
          </Reveal>
          <div className="steps">
            {[
              [
                "01",
                "Start with what you’re thinking.",
                "Bring a question to a focused topic session. Your recent learning context helps keep the thread.",
              ],
              [
                "02",
                "Look at the idea another way.",
                "Explore authored fractions explanations, worked examples, and incremental hints.",
              ],
              [
                "03",
                "Let practice provide the evidence.",
                "Choose an authored exercise. Mathematical verification informs feedback and a transparent progress score.",
              ],
            ].map(([number, title, text], index) => (
              <Reveal key={number} delay={index * 0.07} className="step">
                <span>{number}</span>
                <div>
                  <h3>{title}</h3>
                  <p>{text}</p>
                </div>
                <MoveUpRight size={20} />
              </Reveal>
            ))}
          </div>
        </section>
        <section className="closing-section">
          <Reveal className="page-width closing-inner">
            <span className="eyebrow">
              A SMALL START CAN OPEN SOMETHING BIG.
            </span>
            <h2>
              Your next “aha”
              <br />
              starts with <em>a question.</em>
            </h2>
            <Link href="/sign-in?mode=register" className="button button-white">
              Make room for understanding <ArrowUpRight size={17} />
            </Link>
            <p>
              Explore fractions teaching and a small mathematics exercise
              catalog.
              <br />
              An early learning experience, still growing.
            </p>
          </Reveal>
        </section>
      </main>
      <footer className="site-footer page-width">
        <Brand light />
        <span>A little more understanding, every time.</span>
        <div>
          <a href="#product">Product</a>
          <Link href="/preview">Workspace preview</Link>
          <Link href="/sign-in">Sign in</Link>
        </div>
        <small>© {new Date().getFullYear()} MentorOS</small>
      </footer>
    </div>
  );
}
