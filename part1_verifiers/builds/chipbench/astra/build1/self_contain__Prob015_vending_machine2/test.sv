`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst = '0;
reg d1 = '0;
reg d2 = '0;
reg sel = '0;
wire out1_ref, out1_dut;
wire out2_ref, out2_dut;
wire out3_ref, out3_dut;
RefModule reference (
    .clk(clk),
    .rst(rst),
    .d1(d1),
    .d2(d2),
    .sel(sel),
    .out1(out1_ref),
    .out2(out2_ref),
    .out3(out3_ref)
);
TopModule candidate (
    .clk(clk),
    .rst(rst),
    .d1(d1),
    .d2(d2),
    .sel(sel),
    .out1(out1_dut),
    .out2(out2_dut),
    .out3(out3_dut)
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
if ({out1_ref,out2_ref,out3_ref} !== {out1_dut,out2_dut,out3_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {out1_ref,out2_ref,out3_ref}, {out1_dut,out2_dut,out3_dut});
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
rst=0; repeat(2) tick(); enabled=1; #1; check(); rst=1;
for(k=0;k<2;k=k+1) begin sel=k;
 for(j=0;j<4;j=j+1) begin {d1,d2}=j; repeat(16) tick(); end
end
for(i=0;i<1500;i=i+1) begin {sel,d1,d2}=rnd(0); tick(); if(i%179==0) begin rst=0; #1; check(); tick(); rst=1; end end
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
