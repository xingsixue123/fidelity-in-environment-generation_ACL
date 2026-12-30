`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg a;
    wire match;
    wire match_ref;
    wire match_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({match_ref} !== {match_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;a=0;check;tick;rst_n=1;
a=0;tick;a=1;tick;a=1;tick;a=1;tick;a=0;tick;a=1;tick;a=1;tick;a=1;tick;a=0;tick;
repeat(4)tick;
repeat(700)begin @(negedge clk);a=$urandom;if($urandom%150==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
