'use client';

import Link from 'next/link';

import styles from './Header.module.css';

/**
 * Application Header
 * 
 * Navigation and branding for the Medical Knowledge Graph app.
 */
export function Header() {
    return (
        <header className={styles.header}>
            <div className={styles.container}>
                {/* Logo */}
                <Link href="/" className={styles.logo}>
                    <span className={styles.logoIcon}>🧬</span>
                    <span className={styles.logoText}>MedGraph</span>
                </Link>

                {/* Navigation */}
                <nav className={styles.nav}>
                    <Link href="/" className={styles.navLink}>
                        Query
                    </Link>
                    <Link href="/explore" className={styles.navLink}>
                        Explore
                    </Link>
                    <Link href="/ingest" className={styles.navLink}>
                        Ingest
                    </Link>
                    <Link href="/docs" className={styles.navLink}>
                        API Docs
                    </Link>
                </nav>

                {/* Actions */}
                <div className={styles.actions}>
                    <button className={styles.themeToggle} title="Toggle theme">
                        🌙
                    </button>
                </div>
            </div>
        </header>
    );
}
