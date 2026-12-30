`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg read_en;
    reg write_en;
    reg [7:0] read_addr;
    reg [7:0] write_addr;
    reg [3:0] write_data;
    wire [3:0] read_data;
    wire [3:0] read_data_ref;
    wire [3:0] read_data_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({read_data_ref} !== {read_data_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;read_en=0;write_en=0;read_addr=0;write_addr=0;write_data=0;check;tick;rst_n=1;
for(i=0;i<8;i=i+1)begin write_en=1;write_addr=i;write_data=15-i;read_en=1;read_addr=i;tick;end
repeat(600)begin @(negedge clk);read_en=$urandom;write_en=$urandom;read_addr=$urandom;write_addr=$urandom;write_data=$urandom;if($urandom%150==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
