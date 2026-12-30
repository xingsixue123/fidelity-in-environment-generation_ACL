`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg rst=0;
reg [31:0] excepttype_i=0;
reg [31:0] cp0_epc_i=0;
reg stallreq_from_if=0;
reg stallreq_from_id=0;
reg stallreq_from_ex=0;
reg stallreq_from_mem=0;
wire [31:0] new_pc_ref, new_pc_dut;
wire flush_ref, flush_dut;
wire [5:0] stall_ref, stall_dut;
RefModule good(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
TopModule dut(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (new_pc_ref[bitidx] !== 1'bx && new_pc_dut[bitidx] !== new_pc_ref[bitidx]) errors=errors+1;
if (flush_ref !== 1'bx && flush_dut !== flush_ref) errors=errors+1;
for(integer bitidx=0; bitidx<6; bitidx=bitidx+1) if (stall_ref[bitidx] !== 1'bx && stall_dut[bitidx] !== stall_ref[bitidx]) errors=errors+1;
end endtask
initial begin
rst=1;
#5;
rst=0;
for(step=0;step<160;step=step+1) begin
#3;
excepttype_i=(step%8==0 ? 1 : step%8==1 ? 8 : step%8==2 ? 10 : step%8==3 ? 13 : step%8==4 ? 12 : step%8==5 ? 14 : 0); cp0_epc_i=$urandom; stallreq_from_if=step[0]; stallreq_from_id=step[1]; stallreq_from_ex=step[2]; stallreq_from_mem=step[3];
#1; check();
if (step==80) begin rst=1; end else if(step==82) begin rst=0; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
