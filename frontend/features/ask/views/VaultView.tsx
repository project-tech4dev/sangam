"use client";

import { useEffect, useState } from "react";
import { Upload } from "lucide-react";
import { Tag, Toast } from "@/components/ui";
import type { OrgOption } from "@/components/ui/OrgPicker";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogTitle } from "@/components/ui/dialog";
import type { MeOut } from "@/lib/api";
import { authHeaders } from "@/lib/api/auth-headers";
import { API } from "@/lib/api/rest";
import { NoOrgCard } from "../components/NoOrgCard";
import { OrgSwitch } from "../components/OrgSwitch";
import { hostOf } from "../lib/sources";
import { useOrgChoices } from "../lib/useOrgChoices";
import { type Doc, VAULT_ACCEPT, deleteFromVault, uploadToVault } from "../lib/vault";

type Problem = { title: string; body: string };

const VAULT_TYPES = "PDF, Word, Excel, PowerPoint, CSV, text or images";
const accepted = (name: string) => VAULT_ACCEPT.split(",").some((ext) => name.toLowerCase().endsWith(ext));

export function VaultView({ orgs, me: seed = null }: { orgs: { id: number; slug: string; name: string }[]; me?: MeOut | null }) {
  const { me, choices, label, problem: meProblem } = useOrgChoices(orgs, seed);
  const isStaff = !!me?.is_staff;
  const [picked, setPicked] = useState<OrgOption | null>(null);
  const activeOrg = picked ?? choices[0] ?? null;
  const orgSlug = activeOrg?.slug ?? "";
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [uploading, setUploading] = useState<{ file: string; org: string } | null>(null);
  const [dragging, setDragging] = useState(false);
  const [deleting, setDeleting] = useState<number | null>(null);
  const [pending, setPending] = useState<Doc | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    if (!orgSlug) return;
    setDocs(null);
    authHeaders()
      .then((headers) => fetch(`${API}/api/documents?org=${orgSlug}&limit=100`, { headers }))
      .then((res) => (res.ok ? res.json() : { items: [] }))
      .then((page) => setDocs(page.items ?? []))
      .catch(() => setDocs([]));
  }, [orgSlug, reload]);

  async function onPick(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";  // so the same file can be retried after a failure
    if (file) await upload(file);
  }

  function onDrop(event: React.DragEvent) {
    event.preventDefault();
    setDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) void upload(file);
  }

  async function upload(file: File) {
    if (!activeOrg || !orgSlug || uploading) return;
    if (!accepted(file.name)) {
      setNotice(null);
      setProblem({ title: "This file type isn't supported", body: `${file.name} wasn't uploaded. The Doc Vault takes ${VAULT_TYPES}.` });
      return;
    }
    const target = { slug: orgSlug, name: activeOrg.name };
    setUploading({ file: file.name, org: target.name });
    setProblem(null);
    setNotice(null);
    try {
      await uploadToVault(target.slug, file);
      setNotice(`${file.name} uploaded to ${target.name}.`);
      setReload((n) => n + 1);
    } catch (error) {
      setProblem({ title: "Upload failed", body: error instanceof Error ? error.message : "Upload failed." });
    } finally {
      setUploading(null);
    }
  }

  async function onDelete(doc: Doc) {
    setPending(null);
    setDeleting(doc.id);
    setProblem(null);
    setNotice(null);
    try {
      await deleteFromVault(doc.id);
      setDocs((current) => current?.filter((d) => d.id !== doc.id) ?? current);
      setNotice("Document deleted successfully.");
    } catch (error) {
      setProblem({ title: "Delete failed", body: error instanceof Error ? error.message : "The document could not be deleted. Please try again." });
    } finally {
      setDeleting(null);
    }
  }

  return (
    <div className="view">
      <div className="fm-head">
        <div className="fm-head-text">
          <div className="eyebrow">Doc vault</div>
          <h2 className="view-title">Documents in the base, per organisation</h2>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <OrgSwitch choices={choices} label={label} staff={isStaff} value={activeOrg} onPick={setPicked} />
        </div>
      </div>
      {meProblem && <p className="import-error" role="alert">{meProblem}</p>}
      {problem ? (
        <div className="card" role="alert">
          <div className="card-title">{problem.title}</div>
          <div className="card-body">{problem.body}</div>
        </div>
      ) : null}
      {notice ? <Toast onDismiss={() => setNotice(null)}>{notice}</Toast> : null}
      {me && choices.length === 0 ? (
        <NoOrgCard view="Doc Vault" shows="its documents" />
      ) : !activeOrg ? (
        !meProblem && <div className="muted">Loading…</div>
      ) : (
        <>
          <label
            className="vault-drop"
            data-drag={dragging}
            data-busy={uploading !== null}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
          >
            <Upload className="icon" />
            <span>
              {uploading ? (
                `Uploading ${uploading.file} to ${uploading.org}…`
              ) : (
                <>
                  <strong>Drop a file here, or browse</strong> — for {activeOrg.name}
                </>
              )}
            </span>
            <span className="vault-drop-types">{VAULT_TYPES}</span>
            <input type="file" accept={VAULT_ACCEPT} onChange={onPick} disabled={uploading !== null} className="sr-only" />
          </label>
          {docs !== null && (
            <span className="muted text-sm">{`${docs.length} ${docs.length === 1 ? "document" : "documents"}`}</span>
          )}
          {docs === null ? (
            <div className="muted">Loading…</div>
          ) : docs.length === 0 ? (
            <div className="card">
              <div className="card-title">No documents linked yet</div>
              <div className="card-body">
                The corpus holds 96 documents, but none are linked to this organisation yet — linking
                happens during vetting.
              </div>
            </div>
          ) : (
            <div className="card vault-list">
              {docs.map((doc) => (
                <div key={doc.id} className="vault-row">
                  <span className="vault-type">{(doc.doc_type ?? "DOC").slice(0, 12).toUpperCase()}</span>
                  <div className="vault-text">
                    <div className="vault-name">{docName(doc)}</div>
                    <div className="muted-2 vault-meta">
                      {doc.source_name ?? "unknown source"}
                      {doc.fetched_at ? ` · ${new Date(doc.fetched_at).toLocaleDateString("en-IN")}` : ""}
                    </div>
                  </div>
                  <Tag tone="accent-2">In base</Tag>
                  {isStaff && doc.doc_type === "vault_upload" ? (
                    <button
                      type="button"
                      className="btn btn-ghost"
                      onClick={() => setPending(doc)}
                      disabled={deleting !== null}
                      aria-label={`Delete ${docName(doc)}`}
                    >
                      {deleting === doc.id ? "Deleting…" : "Delete"}
                    </button>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </>
      )}
      <Dialog open={pending !== null} onOpenChange={(open) => !open && setPending(null)}>
        <DialogContent>
          <DialogTitle>Delete this document?</DialogTitle>
          <DialogDescription>
            &ldquo;{pending ? docName(pending) : ""}&rdquo; and its file are removed for good. This cannot be undone.
          </DialogDescription>
          <DialogFooter>
            <DialogClose asChild>
              <button type="button" className="btn btn-ghost">Cancel</button>
            </DialogClose>
            <button type="button" className="btn btn-primary" onClick={() => pending && void onDelete(pending)}>
              Delete
            </button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export function docName(doc: Doc): string {
  return doc.title || doc.source_name || (doc.source_url ? hostOf(doc.source_url) : "") || "Untitled document";
}
