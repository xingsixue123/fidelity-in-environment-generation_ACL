`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst_n;
  reg  valid_in;
  reg [23:0] data_in;
  wire  ref_valid_out, dut_valid_out;
  wire [127:0] ref_data_out, dut_data_out;
  RefModule ref_inst (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(ref_valid_out), .data_out(ref_data_out));
  TopModule dut_inst (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(dut_valid_out), .data_out(dut_data_out));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_valid_out, ref_data_out} !== {dut_valid_out, dut_data_out}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst_n=0;
  initial valid_in=0;
  initial data_in=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst_n=1;
    #1; check;
    repeat (800) begin
      @(negedge clk);
      valid_in=($urandom%4==0);
      data_in=$urandom;
      #1; check;
      @(posedge clk); #2; check;
    end
    @(negedge clk); rst_n=0; #1; check;
    repeat (2) begin @(posedge clk); #2; check; end
    @(negedge clk); rst_n=1; #1; check;
    repeat (24) begin @(posedge clk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
