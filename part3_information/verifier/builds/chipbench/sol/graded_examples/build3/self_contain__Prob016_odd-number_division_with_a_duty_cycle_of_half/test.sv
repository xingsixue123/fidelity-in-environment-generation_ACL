`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  rst;
  reg  clk_in;
  wire  ref_clk_out7, dut_clk_out7;
  RefModule ref_inst (.rst(rst), .clk_in(clk_in), .clk_out7(ref_clk_out7));
  TopModule dut_inst (.rst(rst), .clk_in(clk_in), .clk_out7(dut_clk_out7));
  initial begin clk_in=0; forever #5 clk_in=~clk_in; end
  task check;
    begin
      samples=samples+1;
      if ({ref_clk_out7} !== {dut_clk_out7}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst=0;
  initial begin
    #2;
    repeat (3) @(negedge clk_in);
    #1; check;
    rst=1;
    #1; check;
    repeat (800) begin
      @(negedge clk_in);
      #1; check;
      @(posedge clk_in); #2; check;
    end
    @(negedge clk_in); rst=0; #1; check;
    repeat (2) begin @(posedge clk_in); #2; check; end
    @(negedge clk_in); rst=1; #1; check;
    repeat (24) begin @(posedge clk_in); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
