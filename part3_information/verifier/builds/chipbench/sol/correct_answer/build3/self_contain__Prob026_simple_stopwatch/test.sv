`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  wire [5:0] second_ref;
  wire [5:0] second_dut;
  wire [5:0] minute_ref;
  wire [5:0] minute_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .second(second_ref), .minute(minute_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .second(second_dut), .minute(minute_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^second_ref !== 1'bx) && (second_ref !== second_dut)) begin errors=errors+1; if (errors<8) $display("mismatch second t=%0t ref=%h dut=%h",$time,second_ref,second_dut); end
      if ((^minute_ref !== 1'bx) && (minute_ref !== minute_dut)) begin errors=errors+1; if (errors<8) $display("mismatch minute t=%0t ref=%h dut=%h",$time,minute_ref,minute_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<3900;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
