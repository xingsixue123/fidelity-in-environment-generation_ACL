`timescale 1ns/1ps
module tb;
reg clk_fast = '0;
reg clk_slow = '0;
reg rst_n = '0;
reg data_in = '0;
wire data_out_ref, data_out_dut;
RefModule reference (
    .clk_fast(clk_fast),
    .clk_slow(clk_slow),
    .rst_n(rst_n),
    .data_in(data_in),
    .data_out(data_out_ref)
);
TopModule candidate (
    .clk_fast(clk_fast),
    .clk_slow(clk_slow),
    .rst_n(rst_n),
    .data_in(data_in),
    .data_out(data_out_dut)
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
if ({data_out_ref} !== {data_out_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {data_out_ref}, {data_out_dut});
            end
        end
    end
endtask
always #5 clk_fast=~clk_fast;
initial begin #2; forever #50 clk_slow=~clk_slow; end
always @(posedge clk_fast or negedge clk_fast or posedge clk_slow or negedge clk_slow) begin #1; check(); end
initial begin
rst_n=0; #23; enabled=1; check(); rst_n=1;
for(i=0;i<60;i=i+1) begin
 repeat(41+(rnd(0)%17)) @(negedge clk_fast);
 data_in=1; @(negedge clk_fast); data_in=0;
end
repeat(60) @(negedge clk_fast);
// Two fast cycles with a high level produce two toggles, not an edge-detected event.
data_in=1; repeat(2) @(negedge clk_fast); data_in=0;
repeat(60) @(negedge clk_fast);
data_in=1; @(negedge clk_fast); data_in=0; #3; rst_n=0; #1; check(); #27; rst_n=1;
repeat(70) @(negedge clk_fast);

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
