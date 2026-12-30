`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg [4-1:0] mul_a = '0;
reg [4-1:0] mul_b = '0;
wire [8-1:0] mul_out_ref, mul_out_dut;
RefModule reference (
    .clk(clk),
    .rst_n(rst_n),
    .mul_a(mul_a),
    .mul_b(mul_b),
    .mul_out(mul_out_ref)
);
TopModule candidate (
    .clk(clk),
    .rst_n(rst_n),
    .mul_a(mul_a),
    .mul_b(mul_b),
    .mul_out(mul_out_dut)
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
if ({mul_out_ref} !== {mul_out_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {mul_out_ref}, {mul_out_dut});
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
for(i=0;i<256;i=i+1) begin {mul_a,mul_b}=i; tick(); end
for(i=0;i<700;i=i+1) begin mul_a=rnd(0); mul_b=rnd(0); tick(); if(i%103==0) begin rst_n=0; #1; check(); tick(); rst_n=1; end end
repeat(3) tick();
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
