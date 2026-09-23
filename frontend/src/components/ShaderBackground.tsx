export default function ShaderBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none" style={{ zIndex: 0 }} aria-hidden="true">
      <div className="absolute inset-0 bg-background" />
      <div className="absolute -left-32 -top-32 h-[70vh] w-[70vh] rounded-full bg-primary-container/10 blur-3xl animate-background-pulse" />
      <div className="absolute -right-40 top-1/3 h-[55vh] w-[55vh] rounded-full border border-primary/10 bg-primary-container/5 blur-2xl animate-background-pulse [animation-delay:900ms]" />
      <div className="absolute inset-0 opacity-30" style={{ backgroundImage: 'radial-gradient(circle at center, rgba(255,183,125,0.12) 1px, transparent 1px)', backgroundSize: '48px 48px' }} />
    </div>
  )
}
