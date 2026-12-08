# Permission request (send in week 1)

Send this by email so that the answer is in writing. Fill in the brackets. Keep the reply in a private folder,
not in the repo.

---

**Subject:** Request: personal learning project on a separate Fabric workspace and Snowflake database (public data only)

Hi [manager name],

I am doing a 12-week learning project on how reliable AI data agents are. I compare a Microsoft Fabric data agent
and a Snowflake Cortex Agent on the same business questions, using the public TPC-DS retail benchmark data
(synthetic, generated on my laptop). I would like to run it on our platforms, under these rules:

1. **Separate objects only:** a new Fabric workspace `RetailBench` on our existing capacity, and a new Snowflake
   database `RETAILBENCH` with its own role and an X-SMALL warehouse.
2. **Public data only:** no company data enters these objects, and the role has no access to company data.
3. **Cost cap:** a Snowflake resource monitor of [10] credits a month that suspends the warehouse at 100%;
   Fabric usage stays within our current capacity. I expect [under X credits / under $Y] in total and will
   report usage monthly.
4. **Nothing company-identifying is published:** I will publish code, the test set and aggregate results on GitHub,
   with no tenant names, IDs, screenshots of our environment, or company data.
5. **Time:** evenings and weekends, from [14 Dec 2026] to [7 Mar 2027]. I will delete the objects at the end
   if you prefer.

Could you confirm by reply, or tell me whom I should ask (Fabric capacity admin, Snowflake account admin)?

Thank you,
[your name]
