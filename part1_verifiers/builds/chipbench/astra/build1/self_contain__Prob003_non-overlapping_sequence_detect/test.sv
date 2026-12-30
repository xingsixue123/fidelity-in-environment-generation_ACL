`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg data = '0;
wire match_ref, match_dut;
wire not_match_ref, not_match_dut;
RefModule reference (
    .clk(clk),
    .rst_n(rst_n),
    .data(data),
    .match(match_ref),
    .not_match(not_match_ref)
);
TopModule candidate (
    .clk(clk),
    .rst_n(rst_n),
    .data(data),
    .match(match_dut),
    .not_match(not_match_dut)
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
if ({match_ref,not_match_ref} !== {match_dut,not_match_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {match_ref,not_match_ref}, {match_dut,not_match_dut});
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
for(i=0;i<64;i=i+1) for(j=5;j>=0;j=j-1) begin data=(i>>j)&1; tick(); end
for(k=0;k<6;k=k+1) begin
 for(i=0;i<k;i=i+1) begin data=1; tick(); end
 rst_n=0; #1; check(); tick(); rst_n=1;
 for(i=0;i<6;i=i+1) begin data=(6'b011100>>(5-i))&1; tick(); end
end
for(i=0;i<1200;i=i+1) begin data=rnd(0); tick(); end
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
