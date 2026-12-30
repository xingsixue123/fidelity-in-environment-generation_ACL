`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg [7:0] A;
    reg [7:0] B;
    reg vld_in;
    wire [15:0] lcm_out;
    wire [7:0] mcd_out;
    wire vld_out;
    wire [15:0] lcm_out_ref;
    wire [15:0] lcm_out_dut;
    wire [7:0] mcd_out_ref;
    wire [7:0] mcd_out_dut;
    wire vld_out_ref;
    wire vld_out_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_ref),
        .mcd_out(mcd_out_ref),
        .vld_out(vld_out_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_dut),
        .mcd_out(mcd_out_dut),
        .vld_out(vld_out_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({lcm_out_ref, mcd_out_ref, vld_out_ref} !== {lcm_out_dut, mcd_out_dut, vld_out_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;A=0;B=0;vld_in=0;check;tick;rst_n=1;
for(i=0;i<24;i=i+1)begin
 case(i)
  0:begin A=0;B=0;end 1:begin A=0;B=7;end 2:begin A=9;B=0;end
  3:begin A=1;B=255;end 4:begin A=255;B=1;end 5:begin A=255;B=255;end
  6:begin A=12;B=18;end 7:begin A=17;B=13;end 8:begin A=128;B=2;end
  default:begin A=$urandom;B=$urandom;end
 endcase
 @(negedge clk);vld_in=1;tick;@(negedge clk);vld_in=0;
 while(!vld_out_ref)tick;
 tick;
end
// Ignore a new request while busy, then recover through reset.
A=255;B=1;vld_in=1;tick;vld_in=0;repeat(5)tick;A=3;B=4;vld_in=1;tick;vld_in=0;
while(!vld_out_ref)tick;tick;
A=200;B=1;vld_in=1;tick;vld_in=0;repeat(10)tick;rst_n=0;check;tick;rst_n=1;tick;
        $finish;
    end

    initial begin #500000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
