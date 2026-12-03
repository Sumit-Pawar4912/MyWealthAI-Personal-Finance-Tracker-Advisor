export const formatRupees = (amount: number | null | undefined): string => {
  const val = Number(amount ?? 0)
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number.isFinite(val) ? val : 0)
}

export const formatCompactRupees = (amount: number | null | undefined): string => {
  const val = Number(amount ?? 0)
  if (!Number.isFinite(val)) return '₹0'
  if (Math.abs(val) >= 100000) return `₹${(val / 100000).toFixed(2)}L`
  if (Math.abs(val) >= 1000) return `₹${(val / 1000).toFixed(1)}K`
  return `₹${val.toFixed(0)}`
}
