`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst;
  reg  d1;
  reg  d2;
  reg  sel;
  wire  out1_ref;
  wire  out1_dut;
  wire  out2_ref;
  wire  out2_dut;
  wire  out3_ref;
  wire  out3_dut;
  RefModule good(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
  TopModule dut(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^out1_ref !== 1'bx) && (out1_ref !== out1_dut)) begin errors=errors+1; if (errors<8) $display("mismatch out1 t=%0t ref=%h dut=%h",$time,out1_ref,out1_dut); end
      if ((^out2_ref !== 1'bx) && (out2_ref !== out2_dut)) begin errors=errors+1; if (errors<8) $display("mismatch out2 t=%0t ref=%h dut=%h",$time,out2_ref,out2_dut); end
      if ((^out3_ref !== 1'bx) && (out3_ref !== out3_dut)) begin errors=errors+1; if (errors<8) $display("mismatch out3 t=%0t ref=%h dut=%h",$time,out3_ref,out3_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst=1'b0;
    d1='0;
    d2='0;
    sel='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst=1'b1;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      rst=(i==205 || i==206) ? 1'b0 : 1'b1;
      d1=((i%17)<5 || i%17==10);
      d2=(((i%17)>=5 && (i%17)<9) || i%17==10);
      sel=(i/40)%2;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
