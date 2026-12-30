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
    reg data_valid;
    wire match;
    wire match_ref;
    wire match_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(match_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(match_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({match_ref} !== {match_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;data=0;data_valid=0;check;tick;rst_n=1;
data_valid=1;data=0;tick;data=1;tick;data=1;tick;data=0;tick;data_valid=0;tick;data_valid=1;
repeat(700)begin @(negedge clk);data=$urandom;data_valid=($urandom%4!=0);if($urandom%150==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
