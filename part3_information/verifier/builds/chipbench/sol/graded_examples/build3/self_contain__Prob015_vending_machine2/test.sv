`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst;
  reg  d1;
  reg  d2;
  reg  sel;
  wire  ref_out1, dut_out1;
  wire  ref_out2, dut_out2;
  wire  ref_out3, dut_out3;
  RefModule ref_inst (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(ref_out1), .out2(ref_out2), .out3(ref_out3));
  TopModule dut_inst (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(dut_out1), .out2(dut_out2), .out3(dut_out3));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_out1, ref_out2, ref_out3} !== {dut_out1, dut_out2, dut_out3}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst=0;
  initial d1=0;
  initial d2=0;
  initial sel=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst=1;
    #1; check;
    repeat (800) begin
      @(negedge clk);
      d1=($urandom%4==0);
      d2=($urandom%4==0);
      sel=($urandom%4==0);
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
