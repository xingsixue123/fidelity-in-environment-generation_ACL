`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst = '0;
reg signed_div_i = '0;
reg [32-1:0] opdata1_i = '0;
reg [32-1:0] opdata2_i = '0;
reg start_i = '0;
reg annul_i = '0;
wire [64-1:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;
RefModule reference (
    .clk(clk),
    .rst(rst),
    .signed_div_i(signed_div_i),
    .opdata1_i(opdata1_i),
    .opdata2_i(opdata2_i),
    .start_i(start_i),
    .annul_i(annul_i),
    .result_o(result_o_ref),
    .ready_o(ready_o_ref)
);
TopModule candidate (
    .clk(clk),
    .rst(rst),
    .signed_div_i(signed_div_i),
    .opdata1_i(opdata1_i),
    .opdata2_i(opdata2_i),
    .start_i(start_i),
    .annul_i(annul_i),
    .result_o(result_o_dut),
    .ready_o(ready_o_dut)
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
if ({result_o_ref,ready_o_ref} !== {result_o_dut,ready_o_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {result_o_ref,ready_o_ref}, {result_o_dut,ready_o_dut});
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
task run_div(input mode,input [31:0] a,input [31:0] b);
begin
 signed_div_i=mode; opdata1_i=a; opdata2_i=b; start_i=1; annul_i=0; tick();
 repeat(b==0?2:34) tick(); repeat(3) tick(); start_i=0; tick(); tick();
end endtask
initial begin
rst=1; repeat(2) tick(); enabled=1; #1; check(); rst=0;

run_div(0,0,1); run_div(0,32'hffffffff,1); run_div(0,32'hffffffff,32'h80000000);
run_div(0,32'hffffffff,0); run_div(1,32'h80000000,32'hffffffff);
run_div(1,-17,5); run_div(1,17,-5); run_div(1,-17,-5); run_div(1,0,7);
for(i=0;i<90;i=i+1) run_div(i&1,rnd(0),rnd(0));
// Change only the late sign controls, leaving captured magnitudes unchanged.
signed_div_i=1; opdata1_i=31; opdata2_i=7; start_i=1; tick();
repeat(32) tick(); opdata1_i=32'h8000001f; tick(); opdata1_i=31; tick();
repeat(3) tick(); start_i=0; tick();
// Cancel at several interior points, then prove a fresh operation works.
for(j=0;j<5;j=j+1) begin
 opdata1_i=32'hfedcba98; opdata2_i=37; signed_div_i=0; start_i=1; tick();
 repeat(j*7+1) tick(); annul_i=1; tick(); start_i=0; annul_i=0; repeat(3) tick();
 run_div(0,100+j,3);
end
// Dropping start only on completion discards the pending result.
start_i=1; opdata1_i=200; opdata2_i=9; tick(); repeat(33) tick(); start_i=0; tick(); repeat(3) tick();
run_div(1,-122,11);
start_i=1; opdata1_i=12345; opdata2_i=37; tick(); repeat(8) tick();
start_i=0; repeat(5) tick(); start_i=1; repeat(21) tick();
repeat(2) tick(); start_i=0; tick();
start_i=1; tick(); repeat(12) tick(); rst=1; tick(); start_i=0; rst=0; tick(); run_div(0,999,13);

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
