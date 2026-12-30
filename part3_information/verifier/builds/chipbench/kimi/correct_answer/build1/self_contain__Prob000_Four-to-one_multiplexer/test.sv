`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [1:0] d0;
    reg [1:0] d1;
    reg [1:0] d2;
    reg [1:0] d3;
    reg [1:0] sel;
    wire [1:0] mux_out;
    wire [1:0] mux_out_ref;
    wire [1:0] mux_out_dut;

    RefModule ref_i (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_ref));
    TopModule dut_i (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({mux_out_ref} !== {mux_out_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
d0=0;d1=0;d2=0;d3=0;sel=0;check;for(i=0;i<1024;i=i+1)begin {d0,d1,d2,d3,sel}=i;check;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
