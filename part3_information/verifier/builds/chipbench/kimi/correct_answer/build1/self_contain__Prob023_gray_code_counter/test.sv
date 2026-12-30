`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    wire [3:0] gray_out;
    wire [3:0] gray_out_ref;
    wire [3:0] gray_out_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .gray_out(gray_out_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .gray_out(gray_out_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({gray_out_ref} !== {gray_out_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;check;tick;rst_n=1;repeat(45)tick;rst_n=0;check;tick;rst_n=1;repeat(100)tick;
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
