`timescale 1ns/1ps
module tb;
reg rst = '0;
reg [32-1:0] excepttype_i = '0;
reg [32-1:0] cp0_epc_i = '0;
reg stallreq_from_if = '0;
reg stallreq_from_id = '0;
reg stallreq_from_ex = '0;
reg stallreq_from_mem = '0;
wire [32-1:0] new_pc_ref, new_pc_dut;
wire flush_ref, flush_dut;
wire [6-1:0] stall_ref, stall_dut;
RefModule reference (
    .rst(rst),
    .excepttype_i(excepttype_i),
    .cp0_epc_i(cp0_epc_i),
    .stallreq_from_if(stallreq_from_if),
    .stallreq_from_id(stallreq_from_id),
    .stallreq_from_ex(stallreq_from_ex),
    .stallreq_from_mem(stallreq_from_mem),
    .new_pc(new_pc_ref),
    .flush(flush_ref),
    .stall(stall_ref)
);
TopModule candidate (
    .rst(rst),
    .excepttype_i(excepttype_i),
    .cp0_epc_i(cp0_epc_i),
    .stallreq_from_if(stallreq_from_if),
    .stallreq_from_id(stallreq_from_id),
    .stallreq_from_ex(stallreq_from_ex),
    .stallreq_from_mem(stallreq_from_mem),
    .new_pc(new_pc_dut),
    .flush(flush_dut),
    .stall(stall_dut)
);
integer errors=0, samples=0;
reg enabled=0, done=0;
integer i,j,k;
reg [31:0] rng=32'hc0ffee31;
function [31:0] rnd;
    input dummy;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        rnd=rng;
    end
endfunction
// Compare after delta-cycle and nonblocking updates have settled.
task check;
    begin
        if(enabled) begin
            samples=samples+1;
if ({flush_ref,stall_ref} !== {flush_dut,stall_dut} ||
 ((rst || excepttype_i==0 || excepttype_i==1 || excepttype_i==8 || excepttype_i==10 || excepttype_i==12 || excepttype_i==13 || excepttype_i==14) && new_pc_ref!==new_pc_dut)) errors=errors+1;
        end
    end
endtask

initial begin
enabled=1;
for(i=0;i<32;i=i+1) for(j=0;j<16;j=j+1) begin
 {rst,stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=i;
 excepttype_i=j; cp0_epc_i=rnd(0); #1; check();
end
for(i=0;i<200;i=i+1) begin rst=0; excepttype_i=rnd(0); cp0_epc_i=rnd(0); #1; check(); end
done=1; $finish;
end
initial begin
    #100000000; $display("TIMEOUT"); $finish;
end
final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
end
endmodule
