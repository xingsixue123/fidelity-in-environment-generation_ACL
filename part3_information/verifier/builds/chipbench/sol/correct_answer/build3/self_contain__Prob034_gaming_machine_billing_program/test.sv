`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg [9:0] money;
  reg  set;
  reg  boost;
  wire [9:0] remain_ref;
  wire [9:0] remain_dut;
  wire  yellow_ref;
  wire  yellow_dut;
  wire  red_ref;
  wire  red_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^remain_ref !== 1'bx) && (remain_ref !== remain_dut)) begin errors=errors+1; if (errors<8) $display("mismatch remain t=%0t ref=%h dut=%h",$time,remain_ref,remain_dut); end
      if ((^yellow_ref !== 1'bx) && (yellow_ref !== yellow_dut)) begin errors=errors+1; if (errors<8) $display("mismatch yellow t=%0t ref=%h dut=%h",$time,yellow_ref,yellow_dut); end
      if ((^red_ref !== 1'bx) && (red_ref !== red_dut)) begin errors=errors+1; if (errors<8) $display("mismatch red t=%0t ref=%h dut=%h",$time,red_ref,red_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    money='0;
    set='0;
    boost='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      money=(i%9==0) ? 10'd20 : (i%11);
      set=(i%31==0 || i%31==1);
      boost=(i/41)%2;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
