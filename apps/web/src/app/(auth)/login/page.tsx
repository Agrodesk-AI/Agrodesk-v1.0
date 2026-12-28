import { Entry } from "@/components/account/entry";

export default async function Login({searchParams}:{searchParams:Promise<{role?:string}>}) {
  const {role} = await searchParams;
  return <Entry signup={false} initial={role === "dealer" ? "dealer" : role === "farmer" ? "farmer" : null} />;
}
