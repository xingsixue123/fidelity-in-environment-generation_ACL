`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst_n;
  reg  valid_in;
  reg [23:0] data_in;
  wire  valid_out_ref;
  wire  valid_out_dut;
  wire [127:0] data_out_ref;
  wire [127:0] data_out_dut;
  RefModule good(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_ref), .data_out(data_out_ref));
  TopModule dut(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_dut), .data_out(data_out_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^valid_out_ref !== 1'bx) && (valid_out_ref !== valid_out_dut)) begin errors=errors+1; if (errors<8) $display("mismatch valid_out t=%0t ref=%h dut=%h",$time,valid_out_ref,valid_out_dut); end
      if ((^data_out_ref !== 1'bx) && (data_out_ref !== data_out_dut)) begin errors=errors+1; if (errors<8) $display("mismatch data_out t=%0t ref=%h dut=%h",$time,data_out_ref,data_out_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst_n=1'b0;
    valid_in='0;
    data_in='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst_n=1'b1;
    #1; check();
    for(i=0;i<250;i=i+1) begin
      @(negedge clk);
      rst_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      valid_in=((i%23)<17);
      data_in=$urandom;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
