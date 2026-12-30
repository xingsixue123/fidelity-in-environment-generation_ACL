`timescale 1ps/1ps
module tb;
  reg rst; reg [31:0] excepttype_i,cp0_epc_i; reg sif,sid,sex,smem;
  logic [31:0] npc_ref,npc_dut; logic flush_ref,flush_dut; logic [5:0] stall_ref,stall_dut;
  integer errors=0,samples=0,i;
  wire stall_case;
  assign stall_case=!rst && excepttype_i==0 && (sif||sid||sex||smem);
  RefModule u_ref(.rst,.excepttype_i,.cp0_epc_i,.stallreq_from_if(sif),.stallreq_from_id(sid),.stallreq_from_ex(sex),.stallreq_from_mem(smem),.new_pc(npc_ref),.flush(flush_ref),.stall(stall_ref));
  TopModule dut(.rst,.excepttype_i,.cp0_epc_i,.stallreq_from_if(sif),.stallreq_from_id(sid),.stallreq_from_ex(sex),.stallreq_from_mem(smem),.new_pc(npc_dut),.flush(flush_dut),.stall(stall_dut));
  initial begin
    rst=0; excepttype_i=0; cp0_epc_i=0; sif=0; sid=0; sex=0; smem=0; #1;
    for(i=0;i<1000;i++) begin
      rst=(i%100==0); excepttype_i=(i%7==0)?(i%12==0?32'he:(i%5==0?32'h1:(i%3==0?32'h8:32'ha))):0;
      cp0_epc_i=$urandom; sif=$urandom&1;sid=$urandom&1;sex=$urandom&1;smem=$urandom&1;
      #1 samples++;
      if((!stall_case && npc_dut!==npc_ref)||flush_dut!==flush_ref||stall_dut!==stall_ref) errors++;
    end
    #1 $finish;
  end
  initial begin #10000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
