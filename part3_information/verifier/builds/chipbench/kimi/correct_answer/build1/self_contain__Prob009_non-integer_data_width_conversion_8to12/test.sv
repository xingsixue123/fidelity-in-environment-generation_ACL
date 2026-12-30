`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg valid_in;
    reg [7:0] data_in;
    wire valid_out;
    wire [11:0] data_out;
    wire valid_out_ref;
    wire valid_out_dut;
    wire [11:0] data_out_ref;
    wire [11:0] data_out_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_ref),
        .data_out(data_out_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_dut),
        .data_out(data_out_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({valid_out_ref, data_out_ref} !== {valid_out_dut, data_out_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;valid_in=0;data_in=0;check;tick;rst_n=1;
for(i=0;i<30;i=i+1)begin valid_in=1;data_in=8'h80+i;tick;if(i%5==0)begin valid_in=0;tick;end end
repeat(500)begin valid_in=$urandom;data_in=$urandom;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
