`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg set = '0;
reg [4-1:0] set_num = '0;
wire zero_ref, zero_dut;
wire [4-1:0] number_ref, number_dut;
RefModule reference (
    .clk(clk),
    .rst_n(rst_n),
    .set(set),
    .set_num(set_num),
    .zero(zero_ref),
    .number(number_ref)
);
TopModule candidate (
    .clk(clk),
    .rst_n(rst_n),
    .set(set),
    .set_num(set_num),
    .zero(zero_dut),
    .number(number_dut)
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
if ({zero_ref,number_ref} !== {zero_dut,number_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {zero_ref,number_ref}, {zero_dut,number_dut});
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
repeat(35) tick();
for(i=0;i<16;i=i+1) begin set=1; set_num=i; tick(); tick(); set=0; repeat(19) tick(); end
for(i=0;i<600;i=i+1) begin set=rnd(0); set_num=rnd(0); tick(); if(i%113==0) begin rst_n=0; #1; check(); tick(); rst_n=1; end end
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
