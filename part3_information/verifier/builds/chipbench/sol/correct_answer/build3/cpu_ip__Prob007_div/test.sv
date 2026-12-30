`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst;
  reg  signed_div_i;
  reg [31:0] opdata1_i;
  reg [31:0] opdata2_i;
  reg  start_i;
  reg  annul_i;
  wire [63:0] result_o_ref;
  wire [63:0] result_o_dut;
  wire  ready_o_ref;
  wire  ready_o_dut;
  RefModule good(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
  TopModule dut(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^result_o_ref !== 1'bx) && (result_o_ref !== result_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch result_o t=%0t ref=%h dut=%h",$time,result_o_ref,result_o_dut); end
      if ((^ready_o_ref !== 1'bx) && (ready_o_ref !== ready_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch ready_o t=%0t ref=%h dut=%h",$time,ready_o_ref,ready_o_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst=1'b1;
    signed_div_i='0;
    opdata1_i='0;
    opdata2_i='0;
    start_i='0;
    annul_i='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst=1'b0;
    #1; check();
    for(i=0;i<1050;i=i+1) begin
      @(negedge clk);
      rst=(i==205 || i==206) ? 1'b1 : 1'b0;
      signed_div_i=(i/95)%2;
      opdata1_i=(i%95==33) ? -12345-(i/95) : (((i/95)%2) ? -12345-(i/95) : 12345+(i/95));
      opdata2_i=((i/95)%5==0) ? 0 : (((i/95)%5==1) ? 1 : (((i/95)%5==2) ? ((i%95==33) ? 7 : -7) : (((i/95)%5==3) ? 13 : -1)));
      start_i=((i%95)<80);
      annul_i=(i/95==4 && i%95==20);
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
