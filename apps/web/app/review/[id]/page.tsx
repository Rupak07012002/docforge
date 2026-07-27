import { ReviewDetail } from "@/components/review/review-detail";

export default async function ReviewDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <ReviewDetail taskId={id} />
    </div>
  );
}
