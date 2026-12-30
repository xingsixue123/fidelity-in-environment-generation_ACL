`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg  data;
  wire  match_ref;
  wire  match_dut;
  wire  not_match_ref;
  wire  not_match_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^match_ref !== 1'bx) && (match_ref !== match_dut)) begin errors=errors+1; if (errors<8) $display("mismatch match t=%0t ref=%h dut=%h",$time,match_ref,match_dut); end
      if ((^not_match_ref !== 1'bx) && (not_match_ref !== not_match_dut)) begin errors=errors+1; if (errors<8) $display("mismatch not_match t=%0t ref=%h dut=%h",$time,not_match_ref,not_match_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    data='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      data=(i/6)%2 ? ((6'b010100 >> (5-(i%6))) & 1) : ((6'b011100 >> (5-(i%6))) & 1);
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
