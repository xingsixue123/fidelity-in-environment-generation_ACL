`timescale 1ns/1ps
module tb;
  reg  clk;
  reg  rst;
  reg  signed_div_i;
  reg [31:0] opdata1_i;
  reg [31:0] opdata2_i;
  reg  start_i;
  reg  annul_i;
  wire [63:0] ref_result_o, dut_result_o;
  wire  ref_ready_o, dut_ready_o;
  RefModule ref_u (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(ref_result_o), .ready_o(ref_ready_o));
  TopModule dut_u (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(dut_result_o), .ready_o(dut_ready_o));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_result_o !== dut_result_o) || (ref_ready_o !== dut_ready_o)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk=0; forever #5 clk=~clk; end
  initial signed_div_i=0;
  initial opdata1_i=0;
  initial opdata2_i=0;
  initial start_i=0;
  initial annul_i=0;
  always @(posedge clk) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst=1;
    #2;
    repeat (2) @(posedge clk); #1; testing=1;
    repeat (3) @(negedge clk);
    rst=0;
    for (i=0;i<600;i=i+1) begin
      @(negedge clk);
      signed_div_i=$urandom;
      opdata1_i=$urandom;
      opdata2_i=(i%96<48) ? 32'd3 : 32'd0;
      start_i=(i%48<42);
      annul_i=(i%190==110);
      if(i==350) rst=1; if(i==353) rst=0;
      #1; check;
    end
    repeat (5) @(negedge clk);
    completed=1;
    $finish;
  end
endmodule
