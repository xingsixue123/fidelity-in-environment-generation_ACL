`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg [10-1:0] money = '0;
reg set = '0;
reg boost = '0;
wire [10-1:0] remain_ref, remain_dut;
wire yellow_ref, yellow_dut;
wire red_ref, red_dut;
RefModule reference (
    .clk(clk),
    .rst_n(rst_n),
    .money(money),
    .set(set),
    .boost(boost),
    .remain(remain_ref),
    .yellow(yellow_ref),
    .red(red_ref)
);
TopModule candidate (
    .clk(clk),
    .rst_n(rst_n),
    .money(money),
    .set(set),
    .boost(boost),
    .remain(remain_dut),
    .yellow(yellow_dut),
    .red(red_dut)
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
if ({remain_ref,yellow_ref,red_ref} !== {remain_dut,yellow_dut,red_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {remain_ref,yellow_ref,red_ref}, {remain_dut,yellow_dut,red_dut});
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
rst_n=0; repeat(2) tick(); enabled=1; #1; check(); rst_n=1;
for(k=0;k<2;k=k+1) begin boost=k;
 for(j=0;j<13;j=j+1) begin set=1; money=j; tick(); set=0; repeat(20) tick(); end
end
set=1; money=1023; repeat(4) tick(); set=0; repeat(10) tick();
for(i=0;i<1500;i=i+1) begin boost=rnd(0); set=(rnd(0)%8==0); money=rnd(0); tick(); if(i%251==0) begin rst_n=0; #1; check(); tick(); rst_n=1; end end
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
