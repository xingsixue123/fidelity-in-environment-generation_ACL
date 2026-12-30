`timescale 1ns/1ps
module tb;
reg clk_in = '0;
reg rst = '0;
wire clk_out7_ref, clk_out7_dut;
RefModule reference (
    .clk_in(clk_in),
    .rst(rst),
    .clk_out7(clk_out7_ref)
);
TopModule candidate (
    .clk_in(clk_in),
    .rst(rst),
    .clk_out7(clk_out7_dut)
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
if ({clk_out7_ref} !== {clk_out7_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {clk_out7_ref}, {clk_out7_dut});
            end
        end
    end
endtask
task tick;
    begin
        #1; check(); #3; clk_in=1; #1; check();
        #4; clk_in=0; #1; check();
    end
endtask

initial begin
rst=0; repeat(2) tick(); enabled=1; #1; check(); rst=1;
repeat(200) tick();
for(i=0;i<14;i=i+1) begin repeat(i+1) tick(); rst=0; #1; check(); tick(); rst=1; repeat(25) tick(); end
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
