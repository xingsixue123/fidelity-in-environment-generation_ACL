`timescale 1ns/1ps
module tb;
  reg  clk_in;
  reg  rst;
  wire  ref_clk_out7, dut_clk_out7;
  RefModule ref_u (.clk_in(clk_in), .rst(rst), .clk_out7(ref_clk_out7));
  TopModule dut_u (.clk_in(clk_in), .rst(rst), .clk_out7(dut_clk_out7));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_clk_out7 !== dut_clk_out7)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk_in=0; forever #5 clk_in=~clk_in; end
  always @(posedge clk_in) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst=0;
    #2;
    repeat (2) @(posedge clk_in); #1; testing=1;
    repeat (3) @(negedge clk_in);
    rst=1;
    for (i=0;i<600;i=i+1) begin
      @(negedge clk_in);
      if(i==350) rst=0; if(i==353) rst=1;
      #1; check;
    end
    repeat (5) @(negedge clk_in);
    completed=1;
    $finish;
  end
endmodule
