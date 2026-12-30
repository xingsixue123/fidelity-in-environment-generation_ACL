`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg [8-1:0] data_in = '0;
reg valid_a = '0;
reg ready_b = '0;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [10-1:0] data_out_ref, data_out_dut;
RefModule reference (
    .clk(clk),
    .rst_n(rst_n),
    .data_in(data_in),
    .valid_a(valid_a),
    .ready_b(ready_b),
    .ready_a(ready_a_ref),
    .valid_b(valid_b_ref),
    .data_out(data_out_ref)
);
TopModule candidate (
    .clk(clk),
    .rst_n(rst_n),
    .data_in(data_in),
    .valid_a(valid_a),
    .ready_b(ready_b),
    .ready_a(ready_a_dut),
    .valid_b(valid_b_dut),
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
if ({ready_a_ref,valid_b_ref,data_out_ref} !== {ready_a_dut,valid_b_dut,data_out_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {ready_a_ref,valid_b_ref,data_out_ref}, {ready_a_dut,valid_b_dut,data_out_dut});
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
valid_a=1; ready_b=1;
for(i=0;i<80;i=i+1) begin data_in=(i<20)?255:i; tick(); end
ready_b=0; repeat(12) begin data_in=rnd(0); tick(); end
ready_b=1; tick(); valid_a=0; repeat(5) tick();
for(i=0;i<1600;i=i+1) begin valid_a=rnd(0); ready_b=(rnd(0)%4==0); data_in=rnd(0); tick(); if(i%233==0) begin rst_n=0; #1; check(); tick(); rst_n=1; end end
ready_b=1; valid_a=1; repeat(32) tick();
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
