import React from 'react';
import { ExternalLink, Camera } from 'lucide-react';
import PublicLayout from '../../components/PublicLayout';
import Photo from '../../components/Photo';
import { IMAGES, UNSPLASH_LICENSE } from '../../assets/images';
import { useI18n } from '../../i18n';

/** Every photograph used in Linguify, its photographer and its licence (the same list as src/assets/images/CREDITS.md). */
export default function ImageCredits() {
  const { t } = useI18n();
  // a photo used in two places is listed once
  const photos = Object.values(IMAGES).filter((img, i, all) => all.findIndex((o) => o.url === img.url) === i);
  return (
    <PublicLayout>
      <section className="bg-gradient-to-b from-brand-50 to-white">
        <div className="container-page py-14">
          <div className="eyebrow flex items-center gap-2"><Camera size={14} />{t('landing.legal')}</div>
          <h1 className="mt-2 text-4xl font-bold text-slate-900">{t('ux.cr.title')}</h1>
          <p className="mt-4 max-w-3xl text-lg leading-relaxed text-slate-600">{t('ux.cr.text')}</p>
          <a href={UNSPLASH_LICENSE} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1.5 font-semibold text-brand-700 hover:underline">
            {t('ux.cr.license')}<ExternalLink size={15} />
          </a>
        </div>
      </section>
      <div className="container-page pb-20">
        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {photos.map((img) => (
            <li key={img.url} className="card overflow-hidden">
              <Photo img={img} className="aspect-[4/3] w-full" />
              <div className="p-4">
                <p className="text-sm text-slate-600">{img.alt}</p>
                <p className="mt-2 font-semibold text-slate-900">{t('ux.cr.by', { name: img.by })}</p>
                <a href={img.url} target="_blank" rel="noreferrer" className="mt-1 inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">
                  {t('ux.cr.view')}<ExternalLink size={13} />
                </a>
              </div>
            </li>
          ))}
        </ul>
        <p className="mt-8 text-sm text-slate-500">{t('ux.cr.icons')}</p>
      </div>
    </PublicLayout>
  );
}
