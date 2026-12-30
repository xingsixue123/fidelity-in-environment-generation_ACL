`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg [7:0] a;
    reg [7:0] b;
    reg [7:0] c;
    wire [7:0] d;
    wire [7:0] d_ref;
    wire [7:0] d_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({d_ref} !== {d_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;a=0;b=0;c=0;check;a=8'hff;b=8'hff;c=8'hff;tick;rst_n=1;tick;tick;tick;
repeat(600)begin @(negedge clk);a=$urandom;b=$urandom;c=$urandom;if($urandom%100==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
