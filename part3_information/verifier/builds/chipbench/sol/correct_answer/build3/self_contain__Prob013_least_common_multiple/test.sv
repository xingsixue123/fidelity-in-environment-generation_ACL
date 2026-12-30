`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg [7:0] A;
  reg [7:0] B;
  reg  vld_in;
  wire [15:0] lcm_out_ref;
  wire [15:0] lcm_out_dut;
  wire [7:0] mcd_out_ref;
  wire [7:0] mcd_out_dut;
  wire  vld_out_ref;
  wire  vld_out_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^lcm_out_ref !== 1'bx) && (lcm_out_ref !== lcm_out_dut)) begin errors=errors+1; if (errors<8) $display("mismatch lcm_out t=%0t ref=%h dut=%h",$time,lcm_out_ref,lcm_out_dut); end
      if ((^mcd_out_ref !== 1'bx) && (mcd_out_ref !== mcd_out_dut)) begin errors=errors+1; if (errors<8) $display("mismatch mcd_out t=%0t ref=%h dut=%h",$time,mcd_out_ref,mcd_out_dut); end
      if ((^vld_out_ref !== 1'bx) && (vld_out_ref !== vld_out_dut)) begin errors=errors+1; if (errors<8) $display("mismatch vld_out t=%0t ref=%h dut=%h",$time,vld_out_ref,vld_out_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    A='0;
    B='0;
    vld_in='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<1500;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      A=((i/90)%7==5) ? 0 : (8'd12 + (i/90)%5);
      B=((i/90)%7==6) ? 0 : (8'd18 + (i/90)%7);
      vld_in=(i%90==0);
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
