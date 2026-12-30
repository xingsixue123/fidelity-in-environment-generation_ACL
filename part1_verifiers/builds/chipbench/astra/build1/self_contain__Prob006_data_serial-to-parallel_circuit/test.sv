`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg valid_a = '0;
reg data_a = '0;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [6-1:0] data_b_ref, data_b_dut;
RefModule reference (
    .clk(clk),
    .rst_n(rst_n),
    .valid_a(valid_a),
    .data_a(data_a),
    .ready_a(ready_a_ref),
    .valid_b(valid_b_ref),
    .data_b(data_b_ref)
);
TopModule candidate (
    .clk(clk),
    .rst_n(rst_n),
    .valid_a(valid_a),
    .data_a(data_a),
    .ready_a(ready_a_dut),
    .valid_b(valid_b_dut),
    .data_b(data_b_dut)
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
if ({ready_a_ref,valid_b_ref,data_b_ref} !== {ready_a_dut,valid_b_dut,data_b_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {ready_a_ref,valid_b_ref,data_b_ref}, {ready_a_dut,valid_b_dut,data_b_dut});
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
valid_a=1; data_a=1; tick();
for(i=0;i<64;i=i+1) for(j=0;j<6;j=j+1) begin data_a=(i>>j)&1; tick(); end
for(i=0;i<1000;i=i+1) begin valid_a=(rnd(0)%3!=0); data_a=rnd(0); tick(); if(i%163==0) begin rst_n=0; #1; check(); tick(); rst_n=1; end end
valid_a=0; repeat(10) tick();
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
