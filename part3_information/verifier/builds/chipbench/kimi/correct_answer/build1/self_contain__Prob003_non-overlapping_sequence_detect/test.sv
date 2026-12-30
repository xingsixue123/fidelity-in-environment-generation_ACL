`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg data;
    wire match;
    wire not_match;
    wire match_ref;
    wire match_dut;
    wire not_match_ref;
    wire not_match_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_ref),
        .not_match(not_match_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_dut),
        .not_match(not_match_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({match_ref, not_match_ref} !== {match_dut, not_match_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;data=0;check;tick;rst_n=1;
for(i=0;i<64;i=i+1)begin for(j=5;j>=0;j=j-1)begin data=(i>>j)&1;tick;end end
repeat(300)begin data=$urandom;tick;end
@(negedge clk)rst_n=0;check;
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
