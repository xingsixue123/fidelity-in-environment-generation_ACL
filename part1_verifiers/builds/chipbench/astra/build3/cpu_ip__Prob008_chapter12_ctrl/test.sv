`timescale 1ns/1ps
module tb;
reg rst = '0;
reg [31:0] excepttype_i = '0;
reg [31:0] cp0_epc_i = '0;
reg stallreq_from_if = '0;
reg stallreq_from_id = '0;
reg stallreq_from_ex = '0;
reg stallreq_from_mem = '0;
wire [31:0] new_pc_ref, new_pc_dut;
wire flush_ref, flush_dut;
wire [5:0] stall_ref, stall_dut;
integer errors=0, samples=0;
integer i,j,k,t;
reg checking=0;
reg [31:0] random_state=32'h7139ac4d;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
RefModule  ref_model (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
TopModule  dut (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if({flush_dut,stall_dut} !== {flush_ref,stall_ref}) bad=1;
if(rst || excepttype_i==0 || excepttype_i==1 || excepttype_i==8 || excepttype_i==10 || excepttype_i==12 || excepttype_i==13 || excepttype_i==14)
if(new_pc_dut !== new_pc_ref) bad=1;
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask



initial begin
 
 checking=1;
 for(i=0;i<2;i=i+1) for(j=0;j<16;j=j+1) for(k=0;k<20;k=k+1) begin
rst=i;{stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=j;
excepttype_i=k;cp0_epc_i=rnd();#2;check;
end
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
