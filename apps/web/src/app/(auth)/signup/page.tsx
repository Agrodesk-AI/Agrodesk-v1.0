import { Entry } from "@/components/account/entry";

export default async function Signup({searchParams}:{searchParams:Promise<{role?:string}>}) {
  const {role} = await searchParams;
  return <Entry signup initial={role === "dealer" ? "dealer" : role === "farmer" ? "farmer" : null} />;
}
