`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg rst;
reg [31:0] excepttype_i;
reg [31:0] cp0_epc_i;
reg stallreq_from_if;
reg stallreq_from_id;
reg stallreq_from_ex;
reg stallreq_from_mem;
wire [31:0] new_pc_ref, new_pc_dut;
wire flush_ref, flush_dut;
wire [5:0] stall_ref, stall_dut;
RefModule u_ref (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
TopModule u_dut (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));
task check; begin
samples=samples+1;
if ((new_pc_dut !== new_pc_ref) || (flush_dut !== flush_ref) || (stall_dut !== stall_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst = 1'b0;
excepttype_i=0;
cp0_epc_i=0;
stallreq_from_if=0;
stallreq_from_id=0;
stallreq_from_ex=0;
stallreq_from_mem=0;
#2;
for(i=0;i<300;i=i+1) begin
#10;
excepttype_i=(i%13==0)?32'h1:(i%13==1)?32'h8:(i%13==2)?32'ha:(i%13==3)?32'hc:(i%13==4)?32'hd:(i%13==5)?32'he:0;
cp0_epc_i=$urandom;
stallreq_from_if=(i%13==0 || i%17==0 || ($urandom%4==0));
stallreq_from_id=(i%13==0 || i%17==0 || ($urandom%4==0));
stallreq_from_ex=(i%13==0 || i%17==0 || ($urandom%4==0));
stallreq_from_mem=(i%13==0 || i%17==0 || ($urandom%4==0));
#1; check();
end
#10; $finish;
end
endmodule
