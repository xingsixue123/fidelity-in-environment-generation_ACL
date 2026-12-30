`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg mode;
    wire [3:0] number;
    wire zero;
    wire [3:0] number_ref;
    wire [3:0] number_dut;
    wire zero_ref;
    wire zero_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_ref),
        .zero(zero_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .mode(mode),
        .number(number_dut),
        .zero(zero_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({number_ref, zero_ref} !== {number_dut, zero_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;mode=1;check;tick;rst_n=1;repeat(15)tick;mode=0;repeat(15)tick;
repeat(500)begin mode=$urandom;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
