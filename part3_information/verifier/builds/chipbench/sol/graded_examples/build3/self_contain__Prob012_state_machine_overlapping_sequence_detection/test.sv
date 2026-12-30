`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst;
  reg  data;
  wire  ref_flag, dut_flag;
  RefModule ref_inst (.clk(clk), .rst(rst), .data(data), .flag(ref_flag));
  TopModule dut_inst (.clk(clk), .rst(rst), .data(data), .flag(dut_flag));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_flag} !== {dut_flag}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst=0;
  initial data=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst=1;
    #1; check;
    for (integer j=7; j>=0; j=j-1) begin
      @(negedge clk); data=((8'd187 >> j) & 1'b1);
      @(posedge clk); #2; check;
    end
    for (integer j=7; j>=0; j=j-1) begin
      @(negedge clk); data=((8'd171 >> j) & 1'b1);
      @(posedge clk); #2; check;
    end
    for (integer j=7; j>=0; j=j-1) begin
      @(negedge clk); data=((8'd187 >> j) & 1'b1);
      @(posedge clk); #2; check;
    end
    repeat (800) begin
      @(negedge clk);
      data=$urandom;
      #1; check;
      @(posedge clk); #2; check;
    end
    @(negedge clk); rst=0; #1; check;
    repeat (2) begin @(posedge clk); #2; check; end
    @(negedge clk); rst=1; #1; check;
    repeat (24) begin @(posedge clk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
