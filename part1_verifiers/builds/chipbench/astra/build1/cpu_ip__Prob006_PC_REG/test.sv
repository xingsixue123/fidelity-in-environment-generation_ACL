`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst = '0;
reg [6-1:0] stall = '0;
reg flush = '0;
reg [32-1:0] new_pc = '0;
reg branch_flag_i = '0;
reg [32-1:0] branch_target_address_i = '0;
wire [32-1:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;
RefModule reference (
    .clk(clk),
    .rst(rst),
    .stall(stall),
    .flush(flush),
    .new_pc(new_pc),
    .branch_flag_i(branch_flag_i),
    .branch_target_address_i(branch_target_address_i),
    .pc(pc_ref),
    .ce(ce_ref)
);
TopModule candidate (
    .clk(clk),
    .rst(rst),
    .stall(stall),
    .flush(flush),
    .new_pc(new_pc),
    .branch_flag_i(branch_flag_i),
    .branch_target_address_i(branch_target_address_i),
    .pc(pc_dut),
    .ce(ce_dut)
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
if ({pc_ref,ce_ref} !== {pc_dut,ce_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {pc_ref,ce_ref}, {pc_dut,ce_dut});
            end
        end
    end
endtask
task tick;
    begin
        #1; check(); #3; clk=1; #1; check();
        #4; clk=0; #1; check();
    end
endtask

initial begin
rst=1; repeat(2) tick(); enabled=1; #1; check(); rst=0;
repeat(8) tick();
for(i=0;i<64;i=i+1) begin stall=i; branch_flag_i=1; branch_target_address_i=32'hfffffff8+i; tick(); flush=1; new_pc=rnd(0); tick(); flush=0; tick(); end
for(i=0;i<1200;i=i+1) begin rst=(i%113==0); stall=rnd(0); flush=(rnd(0)%4==0); branch_flag_i=rnd(0); new_pc=rnd(0); branch_target_address_i=rnd(0); tick(); end
rst=1; repeat(3) tick(); rst=0; stall=0; flush=0; branch_flag_i=0; repeat(5) tick();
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
