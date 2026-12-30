`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst_n;
  reg  set;
  reg [3:0] set_num;
  wire [3:0] ref_number, dut_number;
  wire  ref_zero, dut_zero;
  RefModule ref_inst (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .number(ref_number), .zero(ref_zero));
  TopModule dut_inst (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .number(dut_number), .zero(dut_zero));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_number, ref_zero} !== {dut_number, dut_zero}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst_n=0;
  initial set=0;
  initial set_num=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst_n=1;
    #1; check;
    repeat (800) begin
      @(negedge clk);
      set=($urandom%4==0);
      set_num=$urandom;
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
