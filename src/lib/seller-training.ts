import { useQuery } from "@tanstack/react-query";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export type ModuleProgress = {
  module_id: string;
  quiz_attempted: boolean;
  quiz_passed: boolean;
  proof_status: "not_required" | "not_submitted" | "pending" | "approved" | "rejected";
  rejection_reason: string | null;
  acknowledged: boolean;
  completed: boolean;
};

export type TrainingState = {
  training_verified: boolean;
  training_exempt_for_local_demo: boolean;
  kitchen_status: string;
  retraining_at: string | null;
  modules: ModuleProgress[];
};

/** Training progress for the signed-in seller; null until they have created a kitchen. */
export function useSellerTraining(enabled: boolean) {
  const { user } = useAuth();
  return useQuery({
    queryKey: ["seller-training", user?.id],
    enabled: enabled && !!user && user.role !== "admin",
    staleTime: 60_000,
    retry: false,
    queryFn: () => api.get<TrainingState>("/seller/training").catch((err) => {
      if (err instanceof ApiError && err.status === 404) return null;
      throw err;
    }),
  });
}

export function lessonStatus(module: ModuleProgress): string {
  if (module.completed) return "Complete";
  if (module.proof_status === "rejected") return "Proof rejected";
  if (!module.quiz_attempted) return "Not started";
  if (!module.quiz_passed) return "Quiz not passed yet";
  if (module.proof_status === "pending") return "Proof waiting for admin review";
  if (module.proof_status === "not_required") return "Acknowledgement needed";
  return "Proof needed";
}
