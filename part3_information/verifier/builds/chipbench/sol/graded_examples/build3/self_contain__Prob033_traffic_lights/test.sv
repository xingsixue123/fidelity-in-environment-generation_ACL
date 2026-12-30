`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst_n;
  reg  pass_request;
  wire [7:0] ref_clock, dut_clock;
  wire  ref_red, dut_red;
  wire  ref_yellow, dut_yellow;
  wire  ref_green, dut_green;
  RefModule ref_inst (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(ref_clock), .red(ref_red), .yellow(ref_yellow), .green(ref_green));
  TopModule dut_inst (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(dut_clock), .red(dut_red), .yellow(dut_yellow), .green(dut_green));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_clock, ref_red, ref_yellow, ref_green} !== {dut_clock, dut_red, dut_yellow, dut_green}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst_n=0;
  initial pass_request=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst_n=1;
    #1; check;
    pass_request=0;
    repeat (175) begin @(posedge clk); #2; check; end
    pass_request=1;
    repeat (80) begin @(posedge clk); #2; check; end
    repeat (800) begin
      @(negedge clk);
      pass_request=($urandom%4==0);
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
