`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg [7:0] data_in;
  reg  valid_a;
  reg  ready_b;
  wire  ready_a_ref;
  wire  ready_a_dut;
  wire  valid_b_ref;
  wire  valid_b_dut;
  wire [9:0] data_out_ref;
  wire [9:0] data_out_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^ready_a_ref !== 1'bx) && (ready_a_ref !== ready_a_dut)) begin errors=errors+1; if (errors<8) $display("mismatch ready_a t=%0t ref=%h dut=%h",$time,ready_a_ref,ready_a_dut); end
      if ((^valid_b_ref !== 1'bx) && (valid_b_ref !== valid_b_dut)) begin errors=errors+1; if (errors<8) $display("mismatch valid_b t=%0t ref=%h dut=%h",$time,valid_b_ref,valid_b_dut); end
      if ((^data_out_ref !== 1'bx) && (data_out_ref !== data_out_dut)) begin errors=errors+1; if (errors<8) $display("mismatch data_out t=%0t ref=%h dut=%h",$time,data_out_ref,data_out_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    data_in='0;
    valid_a='0;
    ready_b='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      data_in=$urandom;
      valid_a=((i%23)<17);
      ready_b=((i%41)<33);
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
