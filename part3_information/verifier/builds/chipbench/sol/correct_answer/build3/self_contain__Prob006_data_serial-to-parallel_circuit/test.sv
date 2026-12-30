`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg  valid_a;
  reg  data_a;
  wire  ready_a_ref;
  wire  ready_a_dut;
  wire  valid_b_ref;
  wire  valid_b_dut;
  wire [5:0] data_b_ref;
  wire [5:0] data_b_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^ready_a_ref !== 1'bx) && (ready_a_ref !== ready_a_dut)) begin errors=errors+1; if (errors<8) $display("mismatch ready_a t=%0t ref=%h dut=%h",$time,ready_a_ref,ready_a_dut); end
      if ((^valid_b_ref !== 1'bx) && (valid_b_ref !== valid_b_dut)) begin errors=errors+1; if (errors<8) $display("mismatch valid_b t=%0t ref=%h dut=%h",$time,valid_b_ref,valid_b_dut); end
      if ((^data_b_ref !== 1'bx) && (data_b_ref !== data_b_dut)) begin errors=errors+1; if (errors<8) $display("mismatch data_b t=%0t ref=%h dut=%h",$time,data_b_ref,data_b_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    valid_a='0;
    data_a='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      valid_a=((i%23)<17);
      data_a=$urandom;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
